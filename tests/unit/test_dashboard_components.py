"""Dashboard logic that needs no database."""

import hashlib
import re
from types import SimpleNamespace

import pandas as pd
import pytest
from PIL import Image

from components import theme
from components.common import (
    LOGO,
    _shown,
    build_problems,
    xg_label,
    xg_note_text,
    xg_source_text,
)
from components.pitch import GOAL, NO_GOAL, shot_map


def build(*rows):
    columns = ["resource_type", "node_name", "model", "status", "message"]
    return pd.DataFrame(rows, columns=columns)


OK = ("model", "dim_team", "dim_team", "success", None)


def test_a_passing_build_has_no_problems():
    assert build_problems(build(OK, ("test", "t", "dim_team", "warn", None))) == []


@pytest.mark.parametrize(
    ("row", "replaced", "names"),
    [
        (("test", "unique_x", "mart_x", "fail", None), "Replaced by data that failed", "mart_x"),
        (("test", "assert_sum", None, "fail", None), "those tables were replaced", "assert_sum"),
        (("model", "mart_x", "mart_x", "error", "boom"), "still the old tables", "mart_x"),
        (("model", "mart_x", "mart_x", "skipped", None), "still the old tables", "mart_x"),
        (("unit_test", "ties", "mart_x", "fail", None), "were not built", "ties"),
    ],
)
def test_each_failure_says_what_happened_to_the_table(row, replaced, names):
    (problem,) = build_problems(build(OK, row))
    assert replaced in problem and names in problem
    assert "dim_team" not in problem


def test_a_build_without_results_claims_nothing_about_tables():
    (problem,) = build_problems(build(("invocation", "dbt build", None, "error", "exit 2")))
    assert "not known which tables changed" in problem and "exit 2" in problem
    assert "replaced" not in problem.lower() and "old table" not in problem


def test_an_empty_cell_is_a_dash():
    """The widths of a phone's columns come from these texts, one for each row."""
    values = pd.Series([1.5, None, 3.0])
    assert _shown(values, "{:.1f}") == ["1.5", "–", "3.0"]
    assert _shown(pd.Series(["Kane", None]), None) == ["Kane", "–"]
    assert _shown(pd.Series([None, 2.0]), lambda gap: f"▲{gap:.0f}") == ["–", "▲2"]


def test_xg_label_names_the_source():
    assert xg_label("statsbomb") == "xG (StatsBomb, temporary)"
    assert xg_label("logreg-1") == "xG"
    assert xg_source_text("logreg-1") == "xG model: GoalLens · logreg-1"
    assert xg_source_text("statsbomb") == "xG model: StatsBomb"


def test_xg_note_tells_learned_seasons_from_the_others():
    learned, unseen = "learned from about 70% of the matches of A", "not seen any match of B, C"
    short, both = xg_note_text(["A"], ["B", "C"])
    assert learned in both and unseen in both
    assert "trained on (A)" in short and "not validated for B, C" in short
    _, only_learned = xg_note_text(["A"], [])
    assert learned in only_learned and "not seen any match" not in only_learned
    _, only_unseen = xg_note_text([], ["B", "C"])
    assert unseen in only_unseen and "70%" not in only_unseen


def test_the_xg_note_leads_to_the_model_page_except_on_that_page():
    short, elsewhere = xg_note_text(["A"], ["B"])
    assert "See the xG model page" in elsewhere
    assert xg_note_text(["A"], ["B"], on_model_page=True) == (
        short,
        elsewhere.replace(" See the xG model page for its results on matches it has not seen.", ""),
    )


SHOT = {
    "player_name": "P",
    "team_name": "T",
    "opponent_name": "O",
    "period": 1,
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


def contrast(one: str, other: str) -> float:
    """WCAG 2 contrast ratio of two #rrggbb colours."""

    def luminance(colour):
        parts = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        parts = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts]
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]

    dark, light = sorted((luminance(one), luminance(other)))
    return (light + 0.05) / (dark + 0.05)


@pytest.mark.parametrize("palette", theme.PALETTES.values(), ids=theme.PALETTES)
def test_chart_colours_are_readable_on_their_own_background(palette):
    signs = (palette.blue_text, palette.orange_text, palette.win, palette.draw, palette.loss)
    for text in (palette.ink, palette.grey, palette.green_text, *signs):
        assert contrast(text, palette.surface) >= 4.5
    for mark in (palette.blue, palette.orange, palette.green):
        assert contrast(mark, palette.surface) >= 3
    # The pitch lines are there, and stay behind the shots.
    assert 1.5 <= contrast(palette.grid, palette.surface) <= 2.5


@pytest.mark.parametrize("palette", theme.PALETTES.values(), ids=theme.PALETTES)
def test_a_win_is_green_and_a_loss_is_red(palette):
    def red_and_green(colour):
        return int(colour[1:3], 16), int(colour[3:5], 16)

    (win_red, win_green), (loss_red, loss_green) = map(red_and_green, (palette.win, palette.loss))
    assert win_green > win_red and loss_red > loss_green


@pytest.mark.parametrize(("told", "used"), [(None, "light"), ("light", "light"), ("dark", "dark")])
def test_the_palette_follows_the_browser(monkeypatch, told, used):
    monkeypatch.setattr(theme.st, "context", SimpleNamespace(theme=SimpleNamespace(type=told)))
    assert theme.current_theme() == used
    assert theme.colours() is theme.PALETTES[used]
    assert contrast(theme.PALETTES["dark"].surface, "#000000") < 2  # the dark one is dark


@pytest.mark.parametrize("used", theme.PALETTES)
def test_captions_have_their_full_colour(monkeypatch, used):
    """Streamlit fades captions, which would undo the contrast measured above."""
    monkeypatch.setattr(theme.st, "context", SimpleNamespace(theme=SimpleNamespace(type=used)))
    rule = re.search(r"stCaptionContainer'\] {([^}]*)}", theme.page_style()).group(1)
    assert rule == f"color: {theme.PALETTES[used].grey}; opacity: 1"


def test_the_goallens_logo_contrasts_with_its_theme():
    """Dark ink on light, white ink on dark: swapped files would be nearly invisible."""

    def brightness(name):
        image = Image.open(theme.logo_path(name)).convert("RGBA")
        assert image.getpixel((0, 0))[3] == 0  # no background of its own
        solid = [sum(p[:3]) / 3 for p in image.get_flattened_data() if p[3] > 200]
        return sum(solid) / len(solid)

    assert brightness("light") < 100 < 150 < brightness("dark")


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


@pytest.mark.parametrize("used", theme.PALETTES)
def test_a_goal_is_a_filled_green_dot_and_a_miss_a_hollow_ring(monkeypatch, used):
    monkeypatch.setattr(theme.st, "context", SimpleNamespace(theme=SimpleNamespace(type=used)))
    shots = [SHOT | {"x": 110.0, "y": 10.0, "is_goal": goal} for goal in (True, False)]
    chart = shot_map(pd.DataFrame(shots), "xG")
    results = chart.layer[1].data.set_index("is_goal")["result"].to_dict()
    assert results == {True: GOAL, False: NO_GOAL} == {True: "Goal", False: "No goal"}
    encoding = chart.to_dict()["layer"][1]["encoding"]
    scales = [encoding[channel]["scale"] for channel in ("fill", "stroke")]
    fill, stroke = (dict(zip(s["domain"], s["range"], strict=True)) for s in scales)
    palette = theme.PALETTES[used]
    assert fill == {"Goal": palette.green, "No goal": "transparent"}
    assert stroke == {"Goal": palette.green, "No goal": palette.grey}


def test_each_situation_has_its_own_name():
    names = {"open_play": "Open play", "set_piece": "Set piece", "penalty": "Penalty"}
    shots = [SHOT | {"x": 110.0, "y": 10.0, "situation": situation} for situation in names]
    shown = shot_map(pd.DataFrame(shots), "xG").layer[1].data["situation"]
    assert shown.tolist() == list(names.values())


@pytest.mark.parametrize("used", theme.PALETTES)
def test_the_size_legend_is_visible_in_both_themes(monkeypatch, used):
    monkeypatch.setattr(theme.st, "context", SimpleNamespace(theme=SimpleNamespace(type=used)))
    chart = shot_map(pd.DataFrame([SHOT | {"x": 110.0, "y": 10.0}]), "xG").to_dict()
    legend = chart["layer"][1]["encoding"]["size"]["legend"]
    ink = theme.PALETTES[used].ink
    assert (legend["symbolFillColor"], legend["symbolStrokeColor"]) == (ink, ink)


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
