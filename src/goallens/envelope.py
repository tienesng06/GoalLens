"""Envelope validation: each record has its ids, of the expected type, unique in its file.

Content rules (coordinates, categories) are dbt tests, not loader logic (SPEC §6.2).
Each check returns (valid records, rejects); a reject is (record_key, reason_code, details) and
record_key is the record's position in the file's array.
"""

import uuid
from collections.abc import Callable

from goallens.config import CompetitionSeason

Reject = tuple[str, str, dict]


class _Invalid(Exception):
    def __init__(self, reason: str, field: str):
        self.reason, self.field = reason, field


def _is_int(value: object) -> bool:
    return type(value) is int  # bool is a subclass of int, so isinstance would accept True


def _is_positive_int(value: object) -> bool:
    return _is_int(value) and value >= 1


def _is_uuid(value: object) -> bool:
    try:
        return isinstance(value, str) and str(uuid.UUID(value)) == value.lower()
    except ValueError:
        return False


def _field(record: dict, path: str, check: Callable[[object], bool] = _is_int) -> object:
    value: object = record
    for part in path.split("."):
        if not isinstance(value, dict) or part not in value:
            raise _Invalid("missing_key", path)
        value = value[part]
    if not check(value):
        raise _Invalid("invalid_value", path)
    return value


def _validate(records: list, keys_of: Callable[[dict], list]) -> tuple[list[dict], list[Reject]]:
    """Split records into valid ones and rejects. keys_of returns the record's unique keys."""
    valid, rejects, seen = [], [], set()
    for position, record in enumerate(records):
        key = str(position)
        try:
            if not isinstance(record, dict):
                raise _Invalid("wrong_shape", "")
            keys = keys_of(record)
        except _Invalid as error:
            rejects.append((key, error.reason, {"field": error.field}))
            continue
        duplicates = [k for k in keys if k in seen]
        if duplicates:
            rejects.append((key, "duplicate_key", {"key": repr(duplicates[0])}))
            continue
        seen.update(keys)
        valid.append(record)
    return valid, rejects


def check_competitions(records: list) -> tuple[list[dict], list[Reject]]:
    return _validate(records, lambda r: [(_field(r, "competition_id"), _field(r, "season_id"))])


def check_matches(records: list, pair: CompetitionSeason) -> tuple[list[dict], list[Reject]]:
    def keys(r: dict) -> list:
        match_id = _field(r, "match_id")
        if (_field(r, "competition.competition_id"), _field(r, "season.season_id")) != pair:
            raise _Invalid("wrong_competition_season", "competition.competition_id")
        return [match_id]

    return _validate(records, keys)


def check_events(records: list) -> tuple[list[dict], list[Reject]]:
    return _validate(
        records,
        lambda r: [
            ("id", _field(r, "id", _is_uuid)),
            ("index", _field(r, "index", _is_positive_int)),
        ],
    )


def check_lineups(records: list) -> tuple[list[dict], list[Reject]]:
    return _validate(records, lambda r: [_field(r, "team_id")])
