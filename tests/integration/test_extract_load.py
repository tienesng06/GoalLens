"""Extract and load against the throwaway database, with the synthetic fixtures (SPEC §6.3, M1)."""

import json
import shutil

import psycopg
import pytest
from sqlalchemy import text

from goallens import cli, drift, load
from goallens.config import CompetitionSeason, get_settings
from goallens.extract import ExtractError, landing_dir, run_extract
from goallens.load import LOCK_KEY, LoadLocked, run_load
from tests.conftest import FIXTURES
from tests.integration.conftest import rows

pytestmark = pytest.mark.integration

SHA_A, SHA_B = "a" * 40, "b" * 40
M1, M2 = 9000001, 9000002


@pytest.fixture(autouse=True)
def known_keys(tmp_path, monkeypatch):
    """Known keys built from the fixtures by write_known, minus the deliberately unknown key."""
    path = tmp_path / "known_keys.json"
    monkeypatch.setattr(drift, "KNOWN_KEYS_PATH", path)
    drift.write_known(FIXTURES, (CompetitionSeason(2, 27),))
    edit_json(path, lambda known: known["events"]["optional"].remove("mystery_key"))


def make_settings(tmp_path, sha=SHA_A, **overrides):
    values = {"data_root": tmp_path / "data", "statsbomb_commit_sha": sha, "scope": "2:27"}
    return get_settings().model_copy(update=values | overrides)


def land(settings, source=FIXTURES):
    """Copy files into the landing zone of settings' commit; return that directory."""
    root = landing_dir(settings)
    shutil.copytree(source, root, dirs_exist_ok=True)
    return root


def edit_json(path, change):
    data = json.loads(path.read_text())
    change(data)
    path.write_text(json.dumps(data))


@pytest.fixture
def settings(tmp_path):
    return make_settings(tmp_path)


@pytest.fixture
def root(settings):
    return land(settings)


@pytest.fixture
def remote(settings, fake_source):
    """Settings that download from the fake source, which serves the fixtures at commit A."""
    fake_source.roots[SHA_A] = FIXTURES
    return settings.model_copy(update={"statsbomb_base_url": fake_source.url})


RAW_CONTENT = {
    "competitions": "SELECT competition_id, season_id, payload FROM raw.competitions ORDER BY 1, 2",
    "matches": "SELECT match_id, competition_id, season_id, last_updated, payload "
    "FROM raw.matches ORDER BY 1",
    "events": "SELECT event_id, match_id, event_index, payload FROM raw.events ORDER BY 2, 3",
    "lineups": "SELECT match_id, team_id, payload FROM raw.lineups ORDER BY 1, 2",
}


def raw_content(engine):
    """Raw rows without load bookkeeping columns: what the source says."""
    return {table: rows(engine, sql) for table, sql in RAW_CONTENT.items()}


def full_state(engine):
    tables = ["raw.competitions", "raw.matches", "raw.events", "raw.lineups", "meta.source_files"]
    return {t: sorted(rows(engine, f"SELECT * FROM {t}"), key=str) for t in tables}


def event_count(engine, match_id):
    return rows(engine, "SELECT count(*) FROM raw.events WHERE match_id = :m", m=match_id)[0][0]


def test_first_load_reports_counts(clean_db, settings, root):
    result = run_load(settings, clean_db)
    assert result["status"] == "success"
    assert result["matches_loaded"] == 2
    assert result["events_loaded"] == 51
    # goals counts the raw Goal outcomes, the shootout goal included
    assert result["totals"] == {"matches": 2, "events": 51, "shots": 8, "goals": 5}
    assert result["files_registered"] == 6
    stored = rows(clean_db, "SELECT status, stats->'totals' FROM meta.pipeline_runs")
    assert stored == [("success", result["totals"])]


def test_unknown_key_is_recorded_as_drift(clean_db, settings, root):
    run_load(settings, clean_db)
    drift_rows = rows(
        clean_db,
        "SELECT d.entity, d.key_path, d.change, f.file_path FROM meta.schema_drift d "
        "JOIN meta.source_files f USING (source_file_id)",
    )
    assert drift_rows == [("events", "mystery_key", "new", f"events/{M2}.json")]


def test_missing_required_key_is_recorded_as_drift(clean_db, settings, root):
    edit_json(root / f"events/{M1}.json", lambda events: events[3].pop("minute"))
    run_load(settings, clean_db)
    assert ("minute", "missing") in rows(clean_db, "SELECT key_path, change FROM meta.schema_drift")


def test_every_raw_row_traces_to_file_commit_and_run(clean_db, settings, root):
    run_load(settings, clean_db)
    for table, file_column in [
        ("raw.events", "events_file_id"),
        ("raw.lineups", "lineups_file_id"),
    ]:
        untraced = rows(
            clean_db,
            f"""
            SELECT count(*) FROM {table} t
            LEFT JOIN raw.matches m USING (match_id)
            LEFT JOIN meta.source_files f ON f.source_file_id = t.source_file_id
            LEFT JOIN meta.pipeline_runs r ON r.run_id = m.run_id
            WHERE t.source_file_id IS DISTINCT FROM m.{file_column}
               OR f.commit_sha IS NULL OR r.run_id IS NULL
            """,
        )
        assert untraced == [(0,)], table
    for table in ["raw.matches", "raw.competitions"]:
        untraced = rows(
            clean_db,
            f"SELECT count(*) FROM {table} t LEFT JOIN meta.source_files f USING (source_file_id) "
            "WHERE f.commit_sha IS DISTINCT FROM :sha",
            sha=SHA_A,
        )
        assert untraced == [(0,)], table


def test_second_load_changes_nothing(clean_db, settings, root):
    run_load(settings, clean_db)
    before = full_state(clean_db)
    result = run_load(settings, clean_db)
    assert full_state(clean_db) == before
    assert result["status"] == "success"
    assert (result["matches_loaded"], result["matches_unchanged"]) == (0, 2)
    assert result["files_registered"] == 0


def test_changed_match_replaces_its_events_completely(clean_db, settings, root):
    run_load(settings, clean_db)
    untouched = rows(clean_db, "SELECT * FROM raw.matches WHERE match_id = :m", m=M2)
    events_path = root / f"events/{M1}.json"
    original = json.loads(events_path.read_text())
    removed_id = original[5]["id"]

    def change(events):
        del events[5]  # the source removed an event
        events[4]["minute"] = 11  # and corrected another

    edit_json(events_path, change)
    edit_json(
        root / "matches/2/27.json", lambda ms: ms[0].update(last_updated="2021-01-01T00:00:00")
    )
    result = run_load(settings, clean_db)

    assert result["matches_loaded"] == 1
    assert event_count(clean_db, M1) == len(original) - 1
    assert rows(clean_db, "SELECT 1 FROM raw.events WHERE event_id = :id", id=removed_id) == []
    minute = rows(
        clean_db,
        "SELECT payload->>'minute' FROM raw.events WHERE event_id = :id",
        id=original[4]["id"],
    )
    assert minute == [("11",)]
    assert rows(clean_db, "SELECT * FROM raw.matches WHERE match_id = :m", m=M2) == untouched
    current_file = rows(
        clean_db,
        "SELECT f.size_bytes FROM raw.matches m "
        "JOIN meta.source_files f ON f.source_file_id = m.events_file_id WHERE m.match_id = :m",
        m=M1,
    )
    assert current_file == [(events_path.stat().st_size,)]


def test_a_change_in_the_lineups_alone_reloads_the_match_once(clean_db, settings, root):
    run_load(settings, clean_db)
    edit_json(root / f"lineups/{M1}.json", lambda teams: teams[0].update(team_name="Renamed"))
    assert run_load(settings, clean_db)["matches_loaded"] == 1
    assert run_load(settings, clean_db)["matches_loaded"] == 0
    same_file = rows(
        clean_db,
        "SELECT m.match_id, l.source_file_id = m.lineups_file_id "
        "FROM raw.matches m JOIN raw.lineups l USING (match_id) ORDER BY 1",
    )
    assert same_file == [(M1, True), (M1, True), (M2, True), (M2, True)]


def test_a_then_b_then_a_restores_a(clean_db, tmp_path):
    settings_a, settings_b = make_settings(tmp_path), make_settings(tmp_path, sha=SHA_B)
    land(settings_a)
    root_b = land(settings_b)
    edit_json(root_b / "competitions.json", lambda cs: cs[0].update(competition_name="Renamed"))
    edit_json(root_b / "matches/2/27.json", lambda ms: ms[0].update(home_score=3))
    edit_json(root_b / f"events/{M1}.json", lambda events: events.pop())

    run_load(settings_a, clean_db)
    content_a = raw_content(clean_db)
    run_load(settings_b, clean_db)
    assert raw_content(clean_db) != content_a
    result = run_load(settings_a, clean_db)
    assert raw_content(clean_db) == content_a
    assert (result["matches_loaded"], result["files_registered"]) == (1, 0)


def test_failure_mid_match_keeps_previous_version(clean_db, settings, root, monkeypatch):
    run_load(settings, clean_db)
    before = raw_content(clean_db)
    edit_json(root / f"events/{M1}.json", lambda events: events.pop())

    def fail(*args):
        raise RuntimeError("disk full")

    monkeypatch.setattr(load, "_copy_events", fail)  # fails after the DELETE ran
    result = run_load(settings, clean_db)
    assert result["status"] == "failed"
    assert result["failed_matches"] == [{"match_id": M1, "error": "disk full"}]
    assert raw_content(clean_db) == before


def test_stats_count_only_committed_work(clean_db, settings, root, monkeypatch):
    def change(events):
        del events[3]["id"]  # a rejected record
        events[4]["another_mystery"] = 1  # a drift row

    edit_json(root / f"events/{M1}.json", change)
    copy_events = load._copy_events

    def fail_for_m1(conn, rows):
        rows = list(rows)
        if rows[0][1] == M1:
            raise RuntimeError("disk full")
        copy_events(conn, rows)

    monkeypatch.setattr(load, "_copy_events", fail_for_m1)
    result = run_load(settings, clean_db)
    assert result["failed_matches"] == [{"match_id": M1, "error": "disk full"}]
    counts = rows(
        clean_db,
        "SELECT (SELECT count(*) FROM meta.source_files), "
        "(SELECT count(*) FROM meta.rejected_records), (SELECT count(*) FROM meta.schema_drift)",
    )
    assert counts == [(result["files_registered"], result["rejected"], result["drift"])]
    assert counts == [(4, 0, 1)]  # competitions, matches, M2's two files; M2's unknown key


def test_bad_match_fails_the_run_but_not_the_others(clean_db, settings, root, monkeypatch):
    events_path = root / f"events/{M1}.json"
    good = events_path.read_bytes()
    events_path.write_text("[{not json")
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    monkeypatch.setattr(cli, "make_engine", lambda: clean_db)

    assert cli.main(["load"]) == 1
    assert rows(clean_db, "SELECT match_id FROM raw.matches") == [(M2,)]
    assert rows(clean_db, "SELECT status FROM meta.pipeline_runs") == [("failed",)]

    events_path.write_bytes(good)
    result = run_load(settings, clean_db)
    assert (result["status"], result["matches_loaded"], result["matches_unchanged"]) == (
        "success",
        1,
        1,
    )


@pytest.mark.parametrize(
    ("file", "content", "error"),
    [
        (f"events/{M1}.json", [{"index": 1}], "no valid events"),
        (f"lineups/{M1}.json", [{"team_id": 101}], "1 valid lineups, expected 2"),
    ],
)
def test_match_without_valid_events_or_two_teams_fails(
    clean_db, settings, root, file, content, error
):
    run_load(settings, clean_db)
    before = raw_content(clean_db)
    (root / file).write_text(json.dumps(content))
    result = run_load(settings, clean_db)
    assert result["status"] == "failed"
    assert error in result["failed_matches"][0]["error"]
    assert raw_content(clean_db) == before


def test_invalid_records_are_rejected_and_the_rest_loads(clean_db, settings, root):
    def change(events):
        del events[3]["id"]
        events[4]["index"] = events[5]["index"]

    events_path = root / f"events/{M1}.json"
    edit_json(events_path, change)
    result = run_load(settings, clean_db)
    assert result["status"] == "success"
    assert result["rejected"] == 2
    assert event_count(clean_db, M1) == len(json.loads(events_path.read_text())) - 2
    reasons = rows(
        clean_db, "SELECT record_key, reason_code, stage FROM meta.rejected_records ORDER BY 1"
    )
    assert reasons == [("3", "missing_key", "load"), ("5", "duplicate_key", "load")]


def test_database_error_stops_the_whole_run(clean_db, settings, root, monkeypatch):
    calls = []

    def fail(*args):
        calls.append(1)
        raise psycopg.OperationalError("server closed the connection")

    monkeypatch.setattr(load, "_copy_events", fail)
    with pytest.raises(psycopg.OperationalError):
        run_load(settings, clean_db)
    assert len(calls) == 1  # the second match was not attempted
    assert rows(clean_db, "SELECT count(*) FROM raw.matches") == [(0,)]
    assert rows(clean_db, "SELECT status FROM meta.pipeline_runs") == [("failed",)]


def test_ctrl_c_marks_the_run_failed(clean_db, settings, root, monkeypatch):
    def interrupt(*args):
        raise KeyboardInterrupt

    monkeypatch.setattr(load, "_copy_events", interrupt)
    with pytest.raises(KeyboardInterrupt):
        run_load(settings, clean_db)
    assert rows(clean_db, "SELECT status, stats->>'error' FROM meta.pipeline_runs") == [
        ("failed", "interrupted by user")
    ]


def test_concurrent_load_is_refused(clean_db, settings, root):
    with clean_db.connect() as other:
        other.execute(text("SELECT pg_advisory_lock(:k)"), {"k": LOCK_KEY})
        with pytest.raises(LoadLocked):
            run_load(settings, clean_db)
        other.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": LOCK_KEY})
    assert rows(clean_db, "SELECT count(*) FROM meta.pipeline_runs") == [(0,)]


def test_killed_run_is_marked_interrupted_and_the_lock_is_released(clean_db, settings, root):
    with clean_db.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO meta.pipeline_runs (run_id, commit_sha, scope, status) "
                "VALUES (gen_random_uuid(), :sha, '[]', 'running')"
            ),
            {"sha": SHA_A},
        )
    run_load(settings, clean_db)
    statuses = rows(
        clean_db, "SELECT status, stats->>'error' FROM meta.pipeline_runs ORDER BY started_at"
    )
    assert statuses == [("failed", "interrupted"), ("success", None)]
    with clean_db.connect() as other:
        assert other.scalar(text("SELECT pg_try_advisory_lock(:k)"), {"k": LOCK_KEY})
        other.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": LOCK_KEY})


def test_match_missing_from_a_newer_file_is_kept_and_reported(clean_db, settings, root):
    run_load(settings, clean_db)
    edit_json(root / "matches/2/27.json", lambda ms: ms.pop())
    result = run_load(settings, clean_db)
    assert result["status"] == "success"
    assert result["stale_matches"] == [M2]
    assert event_count(clean_db, M2) > 0


def test_extract_then_rerun_downloads_nothing(clean_db, remote, fake_source):
    first = run_extract(remote, clean_db)
    assert (first["files_downloaded"], first["matches_to_fetch"]) == (6, 2)
    run_load(remote, clean_db)

    total = fake_source.requests.total()
    second = run_extract(remote, clean_db)
    assert second["files_downloaded"] == 0
    assert fake_source.requests.total() == total


def test_new_commit_fetches_only_changed_matches_unless_full(
    clean_db, remote, fake_source, tmp_path
):
    run_extract(remote, clean_db)
    run_load(remote, clean_db)

    changed = tmp_path / "commit_b"
    shutil.copytree(FIXTURES, changed)
    edit_json(changed / "matches/2/27.json", lambda ms: ms[1].update(home_score=2))
    fake_source.roots[SHA_B] = changed
    settings_b = remote.model_copy(update={"statsbomb_commit_sha": SHA_B})
    before = fake_source.data_requests()
    result = run_extract(settings_b, clean_db)
    assert result["matches_to_fetch"] == 1
    assert fake_source.data_requests() - before == 2  # events and lineups of M2 only

    loaded = run_load(settings_b, clean_db)
    assert (loaded["matches_loaded"], loaded["matches_unchanged"]) == (1, 1)

    full = run_extract(settings_b, clean_db, full=True)
    assert (full["matches_to_fetch"], full["files_downloaded"]) == (2, 2)  # M1's files only


def test_extract_rejects_a_scope_missing_at_the_commit(clean_db, remote):
    with pytest.raises(ExtractError, match="2:99 not found"):
        run_extract(remote.model_copy(update={"scope": "2:99"}), clean_db)


def test_failed_download_is_reported_and_the_others_still_land(clean_db, remote, fake_source):
    broken = f"/{SHA_A}/data/events/{M1}.json"
    fake_source.failures[broken] = [404]
    with pytest.raises(ExtractError, match=f"1 file\\(s\\) failed:\nHTTP 404 .*events/{M1}"):
        run_extract(remote, clean_db)
    root = landing_dir(remote)
    assert not (root / f"events/{M1}.json").exists()
    assert (root / f"events/{M2}.json").exists() and (root / f"lineups/{M1}.json").exists()

    rerun = run_extract(remote, clean_db)  # resumes: only the missing file is fetched
    assert rerun["files_downloaded"] == 1
    assert fake_source.requests[broken] == 2


def test_cli_reports_a_database_error_during_copy(clean_db, settings, root, monkeypatch):
    def fail(*args):
        raise psycopg.OperationalError("server closed the connection")

    monkeypatch.setattr(load, "_copy_events", fail)
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    monkeypatch.setattr(cli, "make_engine", lambda: clean_db)
    assert cli.main(["load"]) == 1


def test_cli_records_what_started_the_load(clean_db, settings, root, monkeypatch):
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    monkeypatch.setattr(cli, "make_engine", lambda: clean_db)
    assert cli.main(["load"]) == 0
    assert cli.main(["load", "--trigger", "airflow"]) == 0
    triggers = rows(clean_db, "SELECT trigger FROM meta.pipeline_runs ORDER BY started_at")
    assert triggers == [("cli",), ("airflow",)]
