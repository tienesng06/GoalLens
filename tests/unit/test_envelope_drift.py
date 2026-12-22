from goallens.config import CompetitionSeason
from goallens.drift import build_known, detect, key_paths
from goallens.envelope import check_events, check_lineups, check_matches

EVENT_ID = "9d86a178-3514-45d1-9d14-1372e846d17b"


def reasons(rejects):
    return [(key, reason) for key, reason, _ in rejects]


def test_valid_events_pass():
    valid, rejects = check_events([{"id": EVENT_ID, "index": 1}])
    assert len(valid) == 1 and rejects == []


def test_event_envelope_reasons():
    records = [
        {"index": 1},  # no id
        {"id": "not-a-uuid", "index": 2},
        {"id": EVENT_ID, "index": "3"},
        {"id": EVENT_ID.replace("9d", "aa", 1), "index": 0},
        {"id": EVENT_ID, "index": True},  # bool is not an int here
        "not an object",
    ]
    _, rejects = check_events(records)
    assert reasons(rejects) == [
        ("0", "missing_key"),
        ("1", "invalid_value"),
        ("2", "invalid_value"),
        ("3", "invalid_value"),
        ("4", "invalid_value"),
        ("5", "wrong_shape"),
    ]


def test_duplicate_event_id_or_index_keeps_the_first_record():
    other = EVENT_ID.replace("9d", "aa", 1)
    records = [
        {"id": EVENT_ID, "index": 1},
        {"id": EVENT_ID, "index": 2},
        {"id": other, "index": 1},
    ]
    valid, rejects = check_events(records)
    assert valid == records[:1]
    assert reasons(rejects) == [("1", "duplicate_key"), ("2", "duplicate_key")]


def test_match_must_belong_to_its_file_competition_season():
    pair = CompetitionSeason(2, 27)

    def match(match_id, competition_id, season_id):
        return {
            "match_id": match_id,
            "competition": {"competition_id": competition_id},
            "season": {"season_id": season_id},
        }

    valid, rejects = check_matches([match(1, 2, 27), match(2, 11, 27), {"match_id": 3}], pair)
    assert [m["match_id"] for m in valid] == [1]
    assert reasons(rejects) == [("1", "wrong_competition_season"), ("2", "missing_key")]


def test_lineups_need_unique_team_ids():
    _, rejects = check_lineups([{"team_id": 1}, {"team_id": 1}, {"team_name": "x"}])
    assert reasons(rejects) == [("1", "duplicate_key"), ("2", "missing_key")]


def test_key_paths_flatten_objects_and_lists():
    record = {"id": 1, "shot": {"freeze_frame": [{"location": [1, 2]}, {"teammate": True}]}}
    assert key_paths(record) == {
        "id",
        "shot",
        "shot.freeze_frame",
        "shot.freeze_frame[].location",
        "shot.freeze_frame[].teammate",
    }


def test_known_keys_split_required_and_optional():
    known = build_known({"events": [{"a": 1, "b": {"c": 1}}, {"a": 2}]})
    assert known == {"events": {"required": ["a"], "optional": ["b", "b.c"]}}


def test_drift_reports_new_paths_and_missing_required_paths():
    known = {"required": ["id", "type"], "optional": ["location"]}
    records = [{"id": 1, "type": 1, "location": [1]}, {"id": 2, "mystery": {"x": 1}}]
    assert detect(records, known) == [("mystery", "new"), ("mystery.x", "new"), ("type", "missing")]


def test_absent_optional_path_is_not_drift():
    known = {"required": ["id"], "optional": ["location"]}
    assert detect([{"id": 1}], known) == []
