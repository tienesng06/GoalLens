"""Schema-drift detection: compare the JSON key paths of source records with a committed list.

A key path joins object keys with dots; list items add "[]", e.g. "shot.freeze_frame[].location".
A path is required when every record of its entity has it, optional otherwise (SPEC §6.4).
"""

import json
from collections.abc import Iterable, Iterator
from pathlib import Path

from goallens.config import CompetitionSeason
from goallens.extract import COMPETITIONS_FILE, match_files, matches_file

KNOWN_KEYS_PATH = Path(__file__).with_name("known_keys.json")


def key_paths(value: object, prefix: str = "") -> set[str]:
    """Return every key path in a JSON value."""
    if isinstance(value, dict):
        paths = set()
        for key, child in value.items():
            path = f"{prefix}.{key}" if prefix else key
            paths.add(path)
            paths |= key_paths(child, path)
        return paths
    if isinstance(value, list):
        return set().union(*(key_paths(item, prefix + "[]") for item in value))
    return set()


def detect(records: Iterable[object], known: dict[str, list[str]]) -> list[tuple[str, str]]:
    """Return sorted (key_path, change) pairs: 'new' if unknown, 'missing' if required but absent
    from at least one record."""
    required = set(known["required"])
    allowed = required | set(known["optional"])
    seen: set[str] = set()
    missing: set[str] = set()
    for record in records:
        paths = key_paths(record)
        seen |= paths
        missing |= required - paths
    return sorted([(p, "new") for p in seen - allowed] + [(p, "missing") for p in missing])


def build_known(records_by_entity: dict[str, Iterable[object]]) -> dict[str, dict[str, list[str]]]:
    """Build the known-keys list from source records: required = in every record."""
    known = {}
    for entity, records in records_by_entity.items():
        union: set[str] = set()
        required: set[str] | None = None
        for record in records:
            paths = key_paths(record)
            union |= paths
            required = paths if required is None else required & paths
        required = required or set()
        known[entity] = {"required": sorted(required), "optional": sorted(union - required)}
    return known


def load_known() -> dict[str, dict[str, list[str]]]:
    return json.loads(KNOWN_KEYS_PATH.read_text())


def write_known(root: Path, scope: tuple[CompetitionSeason, ...]) -> dict[str, int]:
    """Rebuild known_keys.json from every landed file of the scope; return paths per entity."""

    def records(relatives: Iterable[str]) -> Iterator[object]:
        for relative in relatives:
            yield from json.loads((root / relative).read_bytes())  # streams one file at a time

    match_ids = [m["match_id"] for pair in scope for m in records([matches_file(pair)])]
    known = build_known(
        {
            "competitions": records([COMPETITIONS_FILE]),
            "matches": records(matches_file(pair) for pair in scope),
            "events": records(match_files(m)[0] for m in match_ids),
            "lineups": records(match_files(m)[1] for m in match_ids),
        }
    )
    KNOWN_KEYS_PATH.write_text(json.dumps(known, indent=1) + "\n")
    return {entity: len(k["required"]) + len(k["optional"]) for entity, k in known.items()}
