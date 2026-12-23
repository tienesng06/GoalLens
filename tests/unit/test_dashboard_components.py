"""Dashboard logic that needs no database."""

import hashlib

import pandas as pd
import pytest

from components.common import LOGO, build_problems, xg_label, xg_note_text
from components.pitch import GOAL, shot_map


def build(*rows):
    columns = ["resource_type", "node_name", "model", "status", "message"]
    return pd.DataFrame(rows, columns=columns)


OK = ("model", "dim_team", "dim_team", "success", None)


def test_a_passing_build_has_no_problems():
    assert build_problems(build(OK, ("test", "t", "dim_team", "warn", None))) == []


@pytest.mark.parametrize(
    ("row", "replaced", "names"),
    [
        (("test", "unique_x", "mart_x", "fail", None), "Đã bị thay", "mart_x"),
        (("test", "assert_sum", None, "fail", None), "các bảng đó đã bị thay", "assert_sum"),
        (("model", "mart_x", "mart_x", "error", "boom"), "vẫn là bảng cũ", "mart_x"),
        (("model", "mart_x", "mart_x", "skipped", None), "vẫn là bảng cũ", "mart_x"),
        (("unit_test", "ties", "mart_x", "fail", None), "không được build", "ties"),
    ],
)
def test_each_failure_says_what_happened_to_the_table(row, replaced, names):
    (problem,) = build_problems(build(OK, row))
    assert replaced in problem and names in problem
    assert "dim_team" not in problem


def test_a_build_without_results_claims_nothing_about_tables():
    (problem,) = build_problems(build(("invocation", "dbt build", None, "error", "exit 2")))
    assert "không biết bảng nào" in problem and "exit 2" in problem
    assert "đã bị thay" not in problem and "bảng cũ" not in problem


def test_xg_label_names_the_source():
    assert xg_label("statsbomb") == "xG (StatsBomb, tạm thời)"
    assert xg_label("logreg-1") == "xG (mô hình logreg-1)"


def test_xg_note_tells_learned_seasons_from_the_others():
    learned, unseen = "đã học từ khoảng 70% số trận của A", "chưa học trận nào của B, C"
    both = xg_note_text(["A"], ["B", "C"])
    assert learned in both and unseen in both
    assert learned in xg_note_text(["A"], []) and "chưa học" not in xg_note_text(["A"], [])
    assert unseen in xg_note_text([], ["B", "C"]) and "70%" not in xg_note_text([], ["B", "C"])


SHOT = {
    "player_name": "P",
    "team_name": "T",
    "opponent_name": "O",
    "minute": 5,
    "outcome_name": "Goal",
    "situation": "set_piece",
    "xg": 0.1,
    "is_goal": True,
    "has_valid_location": True,
}


def test_the_statsbomb_logo_is_the_official_file_unchanged():
    official = "8ba5480785f0dc4be2342ec47c70509483eb79287f85f92be1dfba36fc2872a7"  # SPEC §3.2
    assert hashlib.sha256(LOGO.read_bytes()).hexdigest() == official


def test_shot_map_leaves_out_invalid_locations_and_fits_long_shots():
    shots = pd.DataFrame(
        [
            SHOT | {"x": 120.2, "y": 1.0, "is_goal": True, "has_valid_location": False},
            SHOT | {"x": 108.0, "y": 40.0, "is_goal": True, "has_valid_location": True},
            SHOT | {"x": 40.0, "y": 40.0, "is_goal": False, "has_valid_location": True},
        ]
    )
    chart = shot_map(shots, "xG")
    data = chart.layer[1].data
    assert data["x"].tolist() == [40.0, 108.0]
    assert data["result"].tolist()[1] == GOAL
    # The view is 123 - 38 units high: from 2 units below the shot at x = 40 to above the goal.
    assert (
        "height / 85" in chart.to_dict()["layer"][1]["encoding"]["y"]["scale"]["domain"][0]["expr"]
    )


def test_shot_map_is_not_mirrored_and_keeps_its_proportions():
    """Seen from behind the attack, y = 0 is on the left and the goal (x = 120) at the top."""
    shots = pd.DataFrame([SHOT | {"x": 110.0, "y": 10.0}])
    chart = shot_map(shots, "xG")
    assert chart.layer[1].data[["x", "y"]].to_numpy().tolist() == [[110.0, 10.0]]
    for layer in chart.to_dict()["layer"]:
        x, y = layer["encoding"]["x"], layer["encoding"]["y"]
        assert (x["field"], y["field"]) == ("y", "x")
        # Domains run from left to right and from bottom to top; the unit is the same on both.
        unit = "min(width / 82, height / 63)"
        assert x["scale"] == {"domain": [-1, {"expr": f"width / {unit} - 1"}], "nice": False}
        low = {"expr": f"123 - height / {unit}"}
        assert y["scale"] == {"domain": [low, 123], "nice": False}
