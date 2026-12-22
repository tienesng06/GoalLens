"""Load: validate landed files and replace each match in the raw layer in one transaction.

Flow and failure rules are in SPEC §6.2 and §6.4. In short: one advisory lock per load (shared
with every other writing command), one meta.pipeline_runs row per load, one transaction per match.
A bad match fails alone and the run ends 'failed'; a database outage or Ctrl-C stops the whole run.
"""

import hashlib
import json
import logging
import uuid
from collections import Counter
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

import psycopg
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.exc import OperationalError as SAOperationalError

from goallens import drift
from goallens.config import CompetitionSeason, Settings
from goallens.envelope import Reject, check_competitions, check_events, check_lineups, check_matches
from goallens.extract import COMPETITIONS_FILE, landing_dir, match_files, matches_file

logger = logging.getLogger(__name__)

LOCK_KEY = 7_365_421  # arbitrary constant naming "a goallens command writes" for pg_advisory_lock
STOP_RUN = (SAOperationalError, psycopg.OperationalError)  # database unusable: not a match error


class LoadError(RuntimeError):
    pass


class LoadLocked(LoadError):
    pass


def _parse_list(data: bytes, path: Path) -> list:
    try:
        records = json.loads(data)
    except ValueError as error:
        raise LoadError(f"{path} is not valid JSON: {error}") from None
    if not isinstance(records, list):
        raise LoadError(f"{path}: expected a JSON array")
    return records


def _read_list(path: Path) -> tuple[bytes, list]:
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        raise LoadError(f"{path} not found; run goallens extract first") from None
    return data, _parse_list(data, path)


def _copy_events(conn: Connection, rows: Iterable[tuple]) -> None:
    """Bulk insert with COPY through the psycopg connection behind the SQLAlchemy one."""
    cursor = conn.connection.driver_connection.cursor()
    columns = "event_id, match_id, event_index, payload, source_file_id"
    with cursor, cursor.copy(f"COPY raw.events ({columns}) FROM STDIN") as copy:
        for row in rows:
            copy.write_row(row)


INSERT_REJECT = text("""
    INSERT INTO meta.rejected_records
        (run_id, stage, source_file_id, record_key, reason_code, details)
    VALUES (:run_id, 'load', :file_id, :key, :reason, CAST(:details AS jsonb))
""")

INSERT_DRIFT = text("""
    INSERT INTO meta.schema_drift (run_id, entity, key_path, change, source_file_id)
    VALUES (:run_id, :entity, :key_path, :change, :file_id)
""")

UPSERT_COMPETITION = text("""
    INSERT INTO raw.competitions (competition_id, season_id, payload, source_file_id)
    VALUES (:competition_id, :season_id, CAST(:payload AS jsonb), :file_id)
    ON CONFLICT (competition_id, season_id) DO UPDATE
    SET payload = EXCLUDED.payload, source_file_id = EXCLUDED.source_file_id, loaded_at = now()
    WHERE raw.competitions.payload IS DISTINCT FROM EXCLUDED.payload
""")

UPSERT_MATCH = text("""
    INSERT INTO raw.matches (match_id, competition_id, season_id, last_updated, payload,
                             source_file_id, events_file_id, lineups_file_id, run_id)
    VALUES (:match_id, :competition_id, :season_id, CAST(:last_updated AS timestamp),
            CAST(:payload AS jsonb), :file_id, :events_file_id, :lineups_file_id, :run_id)
    ON CONFLICT (match_id) DO UPDATE
    SET competition_id = EXCLUDED.competition_id, season_id = EXCLUDED.season_id,
        last_updated = EXCLUDED.last_updated, payload = EXCLUDED.payload,
        source_file_id = EXCLUDED.source_file_id, events_file_id = EXCLUDED.events_file_id,
        lineups_file_id = EXCLUDED.lineups_file_id, run_id = EXCLUDED.run_id, loaded_at = now()
""")

CURRENT_MATCHES = text("""
    SELECT m.match_id, m.payload, e.sha256, l.sha256
    FROM raw.matches m
    JOIN meta.source_files e ON e.source_file_id = m.events_file_id
    JOIN meta.source_files l ON l.source_file_id = m.lineups_file_id
    WHERE m.competition_id = :competition_id AND m.season_id = :season_id
""")

TOTALS = text("""
    SELECT count(DISTINCT m.match_id) AS matches, count(e.event_id) AS events,
           count(*) FILTER (WHERE e.payload->'type'->>'name' = 'Shot') AS shots,
           count(*) FILTER (WHERE e.payload->'shot'->'outcome'->>'name' = 'Goal') AS goals
    FROM raw.matches m LEFT JOIN raw.events e USING (match_id)
    WHERE concat(m.competition_id, ':', m.season_id) = ANY(:scope)
""")


class _Run:
    """One load run: holds its id, settings and counters."""

    def __init__(self, settings: Settings, engine: Engine, run_id: uuid.UUID, known: dict):
        self.settings, self.engine, self.run_id, self.known = settings, engine, run_id, known
        self.root = landing_dir(settings)
        self.stats: dict = {
            "files_registered": 0,
            "matches_loaded": 0,
            "matches_unchanged": 0,
            "events_loaded": 0,
            "rejected": 0,
            "drift": 0,
            "failed_matches": [],
            "stale_matches": [],
        }
        self.pending: Counter[str] = Counter()

    @contextmanager
    def transaction(self) -> Iterator[Connection]:
        """A transaction whose counters reach the run's stats only if it commits."""
        self.pending = Counter()
        with self.engine.begin() as conn:
            yield conn
        for key, count in self.pending.items():
            self.stats[key] += count

    def register(
        self, conn: Connection, relative: str, data: bytes, entity: str, match_id: int | None = None
    ) -> tuple[int, bool]:
        """Register a file's content; return (source_file_id, whether it is new)."""
        sha256 = hashlib.sha256(data).hexdigest()
        params = {"file_path": relative, "sha256": sha256}
        file_id = conn.scalar(
            text("""
                INSERT INTO meta.source_files (file_path, commit_sha, sha256, size_bytes, entity,
                                               match_id, retrieved_at, loaded_run_id)
                VALUES (:file_path, :commit_sha, :sha256, :size_bytes, :entity, :match_id,
                        :retrieved_at, :run_id)
                ON CONFLICT (file_path, sha256) DO NOTHING
                RETURNING source_file_id
            """),
            params
            | {
                "commit_sha": self.settings.statsbomb_commit_sha,
                "size_bytes": len(data),
                "entity": entity,
                "match_id": match_id,
                "run_id": self.run_id,
                "retrieved_at": datetime.fromtimestamp((self.root / relative).stat().st_mtime, UTC),
            },
        )
        if file_id is not None:
            self.pending["files_registered"] += 1
            return file_id, True
        existing = conn.scalar(
            text(
                "SELECT source_file_id FROM meta.source_files "
                "WHERE file_path = :file_path AND sha256 = :sha256"
            ),
            params,
        )
        return existing, False

    def record(
        self, conn: Connection, file_id: int, entity: str, records: list, rejects: list[Reject]
    ) -> None:
        """Store envelope rejects and schema drift for one file. Callers do this only for a newly
        registered file, so each file content is reported once, not on every run."""
        if rejects:
            conn.execute(
                INSERT_REJECT,
                [
                    {
                        "run_id": self.run_id,
                        "file_id": file_id,
                        "key": key,
                        "reason": reason,
                        "details": json.dumps(details),
                    }
                    for key, reason, details in rejects
                ],
            )
        changes = drift.detect(records, self.known[entity])
        if changes:
            conn.execute(
                INSERT_DRIFT,
                [
                    {
                        "run_id": self.run_id,
                        "entity": entity,
                        "key_path": path,
                        "change": change,
                        "file_id": file_id,
                    }
                    for path, change in changes
                ],
            )
        self.pending["rejected"] += len(rejects)
        self.pending["drift"] += len(changes)

    def load(self) -> None:
        data, records = _read_list(self.root / COMPETITIONS_FILE)
        valid, rejects = check_competitions(records)
        with self.transaction() as conn:
            file_id, new = self.register(conn, COMPETITIONS_FILE, data, "competitions")
            if new:
                self.record(conn, file_id, "competitions", records, rejects)
            if valid:
                conn.execute(
                    UPSERT_COMPETITION,
                    [
                        {
                            "competition_id": r["competition_id"],
                            "season_id": r["season_id"],
                            "payload": json.dumps(r),
                            "file_id": file_id,
                        }
                        for r in valid
                    ],
                )
        for pair in self.settings.competition_seasons:
            self.load_season(pair)

    def load_season(self, pair: CompetitionSeason) -> None:
        relative = matches_file(pair)
        data, records = _read_list(self.root / relative)
        valid, rejects = check_matches(records, pair)
        with self.transaction() as conn:
            file_id, new = self.register(conn, relative, data, "matches")
            if new:
                self.record(conn, file_id, "matches", records, rejects)
            current = {row[0]: row[1:] for row in conn.execute(CURRENT_MATCHES, pair._asdict())}
        in_file = {r["match_id"] for r in valid}
        stale = sorted(set(current) - in_file)
        if stale:
            # Not deleted: a match missing from a newer file is reported, never removed silently.
            logger.warning(
                "%d loaded match(es) are no longer in %s: %s", len(stale), relative, stale
            )
            self.stats["stale_matches"] += stale
        for record in valid:
            try:
                self.load_match(record, file_id, current.get(record["match_id"]))
            except STOP_RUN:
                raise
            except Exception as error:
                logger.error("match %s failed: %s", record["match_id"], error)
                self.stats["failed_matches"].append(
                    {"match_id": record["match_id"], "error": str(error)}
                )

    def load_match(self, record: dict, matches_file_id: int, current: tuple | None) -> None:
        match_id = record["match_id"]
        events_rel, lineups_rel = match_files(match_id)
        events_path, lineups_path = self.root / events_rel, self.root / lineups_rel
        if not (events_path.exists() and lineups_path.exists()):
            if current and current[0] == record:
                self.stats["matches_unchanged"] += 1  # extract skipped it: record unchanged
                return
            raise LoadError(f"landed file missing for match {match_id}; run goallens extract")
        events_data, lineups_data = events_path.read_bytes(), lineups_path.read_bytes()
        checksums = (
            hashlib.sha256(events_data).hexdigest(),
            hashlib.sha256(lineups_data).hexdigest(),
        )
        if current == (record, *checksums):
            self.stats["matches_unchanged"] += 1
            return

        events = _parse_list(events_data, events_path)
        lineups = _parse_list(lineups_data, lineups_path)
        valid_events, event_rejects = check_events(events)
        valid_lineups, lineup_rejects = check_lineups(lineups)
        if not valid_events:
            raise LoadError(f"match {match_id} has no valid events")
        if len(valid_lineups) != 2:
            raise LoadError(f"match {match_id} has {len(valid_lineups)} valid lineups, expected 2")

        with self.transaction() as conn:
            events_id, new_events = self.register(conn, events_rel, events_data, "events", match_id)
            lineups_id, new_lineups = self.register(
                conn, lineups_rel, lineups_data, "lineups", match_id
            )
            if new_events:
                self.record(conn, events_id, "events", events, event_rejects)
            if new_lineups:
                self.record(conn, lineups_id, "lineups", lineups, lineup_rejects)
            self.replace_match(
                conn, record, matches_file_id, events_id, lineups_id, valid_events, valid_lineups
            )
        self.stats["matches_loaded"] += 1
        self.stats["events_loaded"] += len(valid_events)

    def replace_match(
        self,
        conn: Connection,
        record: dict,
        matches_file_id: int,
        events_id: int,
        lineups_id: int,
        events: list[dict],
        lineups: list[dict],
    ) -> None:
        """Replace-by-match inside the caller's transaction: delete, then insert the new rows."""
        match_id = record["match_id"]
        params = {"match_id": match_id}
        conn.execute(text("DELETE FROM raw.events WHERE match_id = :match_id"), params)
        conn.execute(text("DELETE FROM raw.lineups WHERE match_id = :match_id"), params)
        conn.execute(
            UPSERT_MATCH,
            params
            | {
                "competition_id": record["competition"]["competition_id"],
                "season_id": record["season"]["season_id"],
                "last_updated": record.get("last_updated"),
                "payload": json.dumps(record),
                "file_id": matches_file_id,
                "events_file_id": events_id,
                "lineups_file_id": lineups_id,
                "run_id": self.run_id,
            },
        )
        _copy_events(
            conn,
            ((e["id"], match_id, e["index"], json.dumps(e), events_id) for e in events),
        )
        conn.execute(
            text("""
                INSERT INTO raw.lineups (match_id, team_id, payload, source_file_id)
                VALUES (:match_id, :team_id, CAST(:payload AS jsonb), :file_id)
            """),
            [
                {
                    "match_id": match_id,
                    "team_id": t["team_id"],
                    "payload": json.dumps(t),
                    "file_id": lineups_id,
                }
                for t in lineups
            ],
        )

    def totals(self) -> dict:
        scope = [f"{p.competition_id}:{p.season_id}" for p in self.settings.competition_seasons]
        with self.engine.connect() as conn:
            return dict(conn.execute(TOTALS, {"scope": scope}).mappings().one())


INTERRUPT_STALE_RUNS = text("""
    UPDATE meta.pipeline_runs
    SET status = 'failed', finished_at = now(),
        stats = stats || jsonb_build_object('error', 'interrupted')
    WHERE status = 'running'
""")

INSERT_RUN = text("""
    INSERT INTO meta.pipeline_runs (run_id, trigger, commit_sha, scope, status)
    VALUES (:run_id, :trigger, :commit_sha, CAST(:scope AS jsonb), 'running')
""")


@contextmanager
def pipeline_lock(engine: Engine) -> Iterator[Connection]:
    """Hold the advisory lock every writing command shares; yield the connection holding it.

    Raises LoadLocked if another command holds it.
    """
    with engine.connect() as lock_conn:
        if not lock_conn.scalar(text("SELECT pg_try_advisory_lock(:key)"), {"key": LOCK_KEY}):
            raise LoadLocked("another goallens command is running; try again when it has finished")
        try:
            yield lock_conn
        finally:
            try:
                lock_conn.rollback()
                lock_conn.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": LOCK_KEY})
                lock_conn.commit()
            except DBAPIError:
                lock_conn.invalidate()  # closing the session releases the lock


def _finish(conn: Connection, run_id: uuid.UUID, status: str, stats: dict) -> None:
    conn.execute(
        text(
            "UPDATE meta.pipeline_runs SET status = :status, finished_at = now(), "
            "stats = CAST(:stats AS jsonb) WHERE run_id = :run_id"
        ),
        {"status": status, "stats": json.dumps(stats), "run_id": run_id},
    )
    conn.commit()


def _start_run(conn: Connection, settings: Settings, trigger: str) -> uuid.UUID:
    """Open a 'running' run and commit it at once, so it is visible even if this process dies.
    The caller holds the lock, which proves no other load is alive: a 'running' run was killed."""
    conn.execute(INTERRUPT_STALE_RUNS)
    run_id = uuid.uuid4()
    conn.execute(
        INSERT_RUN,
        {
            "run_id": run_id,
            "trigger": trigger,
            "commit_sha": settings.statsbomb_commit_sha,
            "scope": json.dumps([list(p) for p in settings.competition_seasons]),
        },
    )
    conn.commit()
    return run_id


def run_load(settings: Settings, engine: Engine, trigger: str = "cli") -> dict:
    """Load the landed files for the configured scope; return the run's id, status and stats.

    Raises LoadLocked if another command holds the lock. Re-raises errors that stop
    the run after marking it failed.
    """
    known = drift.load_known()
    with pipeline_lock(engine) as lock_conn:
        run_id = _start_run(lock_conn, settings, trigger)
        run = _Run(settings, engine, run_id, known)
        try:
            run.load()
            run.stats["totals"] = run.totals()
        except BaseException as error:
            reason = "interrupted by user" if isinstance(error, KeyboardInterrupt) else str(error)
            try:
                _finish(lock_conn, run_id, "failed", run.stats | {"error": reason})
            except DBAPIError:
                logger.exception("could not mark run %s as failed", run_id)
            raise
        status = "failed" if run.stats["failed_matches"] else "success"
        _finish(lock_conn, run_id, status, run.stats)
        return {"run_id": str(run_id), "status": status, **run.stats}
