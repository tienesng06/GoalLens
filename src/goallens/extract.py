"""Extract: download the selected StatsBomb files at the pinned commit into the landing zone.

Files at a commit SHA never change, so a file already landed for this commit is never fetched
again. Events and lineups are fetched only for matches whose record differs from the loaded one
(SPEC §6.1, §6.4).
"""

import http.client
import json
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

from sqlalchemy import Engine, text

from goallens.config import CompetitionSeason, Settings
from goallens.envelope import check_matches

logger = logging.getLogger(__name__)

RETRIES = 5
TIMEOUT_SECONDS = 60
WORKERS = 8
RETRYABLE_STATUS = {429, 500, 502, 503, 504}

COMPETITIONS_FILE = "competitions.json"


class ExtractError(RuntimeError):
    pass


def landing_dir(settings: Settings) -> Path:
    return settings.data_root / "landing" / settings.statsbomb_commit_sha


def matches_file(pair: CompetitionSeason) -> str:
    return f"matches/{pair.competition_id}/{pair.season_id}.json"


def match_files(match_id: int) -> tuple[str, str]:
    return f"events/{match_id}.json", f"lineups/{match_id}.json"


def download(url: str, dest: Path, retries: int = RETRIES, backoff: float = 1.0) -> int:
    """Download url to dest atomically; return its size. Retries transient errors only."""
    for attempt in range(1, retries + 1):
        try:
            with urlopen(url, timeout=TIMEOUT_SECONDS) as response:
                # read() without a size raises IncompleteRead if the body is shorter than
                # Content-Length, so a truncated body never reaches dest.
                body = response.read()
            break
        except HTTPError as error:  # before OSError: HTTPError is an OSError subclass
            if error.code not in RETRYABLE_STATUS or attempt == retries:
                raise ExtractError(f"HTTP {error.code} for {url}") from error
            reason = f"HTTP {error.code}"
        except (OSError, http.client.HTTPException) as error:
            if attempt == retries:
                raise ExtractError(f"{url} failed after {retries} attempts: {error!r}") from error
            reason = repr(error)
        delay = backoff * 2 ** (attempt - 1)
        logger.warning(
            "attempt %d for %s failed (%s); retrying in %.0fs", attempt, url, reason, delay
        )
        time.sleep(delay)
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(f"{dest.name}.{os.getpid()}.part")  # unique per process
    part.write_bytes(body)
    os.replace(part, dest)  # atomic: a file under its real name is always complete
    return len(body)


def matches_to_fetch(records: list[dict], loaded: dict[int, dict], full: bool = False) -> list[int]:
    """Match ids whose events and lineups must be fetched: new, changed, or all with full."""
    return [r["match_id"] for r in records if full or loaded.get(r["match_id"]) != r]


def run_extract(settings: Settings, engine: Engine, full: bool = False) -> dict:
    """Land the files for the configured scope. Raises ExtractError listing failed files."""
    started = time.monotonic()
    root = landing_dir(settings)
    base = f"{settings.statsbomb_base_url}/{settings.statsbomb_commit_sha}/data"
    stats = {"files_downloaded": 0, "bytes_downloaded": 0, "files_present": 0}

    def fetch(relative: str) -> Path:
        dest = root / relative
        if dest.exists():
            stats["files_present"] += 1
        else:
            stats["bytes_downloaded"] += download(f"{base}/{relative}", dest)
            stats["files_downloaded"] += 1
        return dest

    competitions = json.loads(fetch(COMPETITIONS_FILE).read_bytes())
    available = {(c.get("competition_id"), c.get("season_id")) for c in competitions}
    records: list[dict] = []
    for pair in settings.competition_seasons:
        if tuple(pair) not in available:
            raise ExtractError(
                f"{pair.competition_id}:{pair.season_id} not found in {COMPETITIONS_FILE} "
                f"at commit {settings.statsbomb_commit_sha}"
            )
        # Same envelope as the loader: no files are fetched for records it would reject.
        records += check_matches(json.loads(fetch(matches_file(pair)).read_bytes()), pair)[0]

    with engine.connect() as conn:
        loaded = dict(
            conn.execute(
                text("SELECT match_id, payload FROM raw.matches WHERE match_id = ANY(:ids)"),
                {"ids": [r["match_id"] for r in records]},
            ).all()
        )
    wanted = matches_to_fetch(records, loaded, full)
    files = [f for match_id in wanted for f in match_files(match_id)]
    missing = [f for f in files if not (root / f).exists()]
    stats["files_present"] += len(files) - len(missing)
    stats["matches_in_scope"] = len(records)
    stats["matches_to_fetch"] = len(wanted)

    failures = []
    pool = ThreadPoolExecutor(WORKERS)
    try:
        for future in [pool.submit(download, f"{base}/{f}", root / f) for f in missing]:
            try:
                stats["bytes_downloaded"] += future.result()
                stats["files_downloaded"] += 1
            except ExtractError as error:
                failures.append(str(error))
    finally:
        pool.shutdown(cancel_futures=True)  # on Ctrl-C, drop queued downloads instead of waiting
    stats["seconds"] = round(time.monotonic() - started, 1)
    if failures:
        raise ExtractError(f"{len(failures)} file(s) failed:\n" + "\n".join(failures))
    return stats
