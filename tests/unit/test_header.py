"""The band, the scorers, the comparing bars and the table styles, without a database (UI-B)."""

import re

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from components import common, theme
from components.header import scorers, versus_expected
from components.pitch import labelled, minute_text, shot_map
from tests.unit.test_dashboard_components import SHOT, contrast


@pytest.mark.parametrize(
    ("period", "minute", "shown"),
    [
        (1, 0, "1'"),
        (1, 44, "45'"),
        (1, 46, "45+2'"),
        (2, 45, "46'"),
        (2, 65, "66'"),  # Vardy at Sunderland, 10 April 2016
        (2, 89, "90'"),
        (2, 94, "90+5'"),  # and his second goal
        (3, 90, "91'"),
        (3, 105, "105+1'"),
        (4, 105, "106'"),
        (4, 120, "120+1'"),
    ],
)
def test_minutes_are_written_as_in_football(period, minute, shown):
    assert minute_text(period, minute) == shown


def goal(player_id, name, period, minute, situation="open_play"):
    return SHOT | {
        "player_id": player_id,
        "player_name": name,
        "period": period,
        "minute": minute,
        "situation": situation,
    }


def test_scorers_come_once_in_the_order_of_their_first_goal():
    goals = [goal(1, "Late", 2, 94), goal(2, "Early", 1, 46), goal(1, "Late", 2, 50, "penalty")]
    # Added time of the first half comes before the 46th minute, whatever the number.
    own = [{"period": 2, "minute": 45}]
    assert scorers(pd.DataFrame(goals), own) == [
        "Early 45+2'",
        "Own goal 46'",
        "Late 51' (pen), 90+5'",
    ]


def test_two_scorers_with_one_name_stay_two_and_a_team_can_have_none():
    goals = pd.DataFrame([goal(1, "Silva", 1, 9), goal(2, "Silva", 1, 19)])
    assert scorers(goals, []) == ["Silva 10'", "Silva 20'"]
    assert scorers(goals[:0], []) == []


def test_a_goal_has_the_same_minute_in_the_band_the_table_and_the_tooltip():
    shots = pd.DataFrame([goal(1, "Vardy", 2, 94) | {"x": 110.0, "y": 40.0}])
    points = shot_map(shots, "xG").layer[1]
    minute = next(
        t["field"] for t in points.to_dict()["encoding"]["tooltip"] if t["title"] == "Min"
    )
    shown = {labelled(shots)["time"][0], points.data[minute].iloc[0]}
    assert shown == {"90+5'"} and scorers(shots, []) == ["Vardy 90+5'"]


@pytest.mark.parametrize(
    ("gap", "sentence"),
    [
        (1.191, "scored 1.19 more than expected"),
        (-12.546, "scored 12.55 fewer than expected"),
        (-0.004, "scored as many as expected"),
    ],
)
def test_the_gap_to_xg_is_a_sentence(gap, sentence):
    assert versus_expected("scored", gap) == sentence


def header_script():
    import pandas as pd

    from components.header import show_header, show_match_header, show_versus

    evil = "A <b>&</b> B"
    show_header(evil, evil, [(evil, evil, evil)])
    summary = {"team_id": [1, 2], "team_name": [evil, "Away"], "goals": [2, 0]}
    own_goals = [[{"period": 1, "minute": 33}], []]
    scored = {
        "team_id": [1],
        "is_goal": [True],
        "player_id": [7],
        "player_name": [evil],
        "period": [1],
        "minute": [9],
        "situation": ["open_play"],
    }
    summary = pd.DataFrame(summary | {"own_goal_times_for": own_goals})
    show_match_header(evil, summary, pd.DataFrame(scored))
    show_versus([(evil, 1.0, 3.0, ".2f"), ("Same", 2, 2, "d"), ("None", 0, 0, "d")])


@pytest.fixture(scope="module")
def html():
    app = AppTest.from_function(header_script).run()
    assert not app.exception
    return [element.proto.body for element in app.get("html")]


def test_names_from_the_source_are_escaped(html):
    escaped = "A &lt;b&gt;&amp;&lt;/b&gt; B"
    assert [body.count(escaped) for body in html] == [5, 3, 1]
    assert not any("A <b>" in body for body in html)
    assert f"<p>{escaped} 10&#x27;</p><p>Own goal 34&#x27;</p>" in html[1]


def test_the_score_stands_between_the_teams(html):
    assert re.search(r"<h2>A .*</h2>.*<b>2 – 0</b>.*<h2>Away</h2></div>", html[1])


def test_the_larger_bar_is_green_and_equal_bars_are_not(html):
    palette = theme.PALETTES["light"]
    bars = re.findall(r"width: (\d+)%; background: (#\w+)", html[2])
    assert bars == [
        ("33", palette.grey),
        ("100", palette.green),
        ("100", palette.grey),
        ("100", palette.grey),
        ("0", palette.grey),
        ("0", palette.grey),
    ]
    assert re.findall(r"<b>([\d.]+)</b>", html[2]) == ["1.00", "3.00", "2", "2", "0", "0"]


def test_the_band_is_readable_everywhere():
    for colour in theme.BAND:
        parts = [int(colour[i : i + 2], 16) for i in (1, 3, 5)]
        box = "#" + "".join(f"{round(p + (255 - p) * theme.BAND_BOX):02x}" for p in parts)
        for background in (colour, box):
            assert contrast(theme.BAND_TEXT, background) >= 4.5
            assert contrast(theme.BAND_NOTE, background) >= 4.5


def test_chosen_labels_use_the_readable_green():
    """Streamlit writes them in the primary colour: 4.41:1 at most on white. The two colours here
    are 4.5:1 apart in both themes, see test_chart_colours_are_readable_on_their_own_background."""
    style, palette = theme.page_style(), theme.PALETTES["light"]
    chosen = re.search(r"\[data-selected='true'\]\s*{([^}]*)}", style).group(1)
    assert chosen == (
        f"background: {palette.green_text} !important; color: {palette.surface} !important"
    )
    assert f"[role='tab'][aria-selected='true'] p {{color: {palette.green_text}}}" in style


@pytest.fixture
def shown(monkeypatch):
    """Call show_table and return the table as text, its styles by cell, and its options."""

    def show(data, columns, **options):
        calls = []
        monkeypatch.setattr(common.st, "dataframe", lambda t, **kw: calls.append((t, kw)))
        common.show_table(pd.DataFrame(data), columns, **options)
        ((table, given),) = calls
        styles = {cell: dict(props) for cell, props in table._compute().ctx.items() if props}
        rows = table.hide(axis="index").to_string(delimiter="|").strip().split("\n")
        return [row.split("|") for row in rows[1:]], styles, given

    return show


def test_signed_numbers_have_a_sign_and_the_colour_of_what_it_means(shown):
    data = {"goal_difference": [3, -2, 0], "goals_minus_xg": [1.234, -0.5, None]}
    rows, styles, given = shown(data, {"goal_difference": "GD", "goals_minus_xg": "G − xG"})
    assert rows == [["+3", "+1.23"], ["-2", "-0.50"], ["+0", "–"]]
    assert given["placeholder"] == "–"
    palette = theme.PALETTES["light"]
    # Above xG is not "good": blue and orange, never the green and red of a win and a loss.
    assert {cell: s["color"] for cell, s in styles.items()} == {
        (0, 0): palette.win,
        (1, 0): palette.loss,
        (0, 1): palette.blue_text,
        (1, 1): palette.orange_text,
    }


def test_the_gap_to_the_xg_rank_is_an_arrow_and_results_have_their_colours(shown):
    data = {"rank_gap": [7, -5, 0], "result": ["W", "L", "D"]}
    rows, styles, _ = shown(data, {"rank_gap": "vs xG", "result": "Result"})
    assert rows == [["▲7", "W"], ["▼5", "L"], ["0", "D"]]
    palette = theme.PALETTES["light"]
    results = [styles[(row, 1)]["color"] for row in range(3)]
    assert results == [palette.win, palette.loss, palette.draw]
    assert [styles[(row, 0)]["color"] for row in (0, 1)] == [palette.blue_text, palette.orange_text]


def test_only_the_highest_value_and_the_bold_column_are_bold(shown):
    data = {"a": [1.5, 2.5, 0.1], "b": [9, 8, 7], "points": [1, 2, 3]}
    names = {"a": "A", "b": "B", "points": "Pts"}
    _, styles, _ = shown(data, names, highest=("a",), bold=("points",))
    assert set(styles) == {(1, 0), (0, 2), (1, 2), (2, 2)}


def test_a_long_name_far_down_the_table_has_room(shown):
    """Streamlit fits a column to its first rows and cut "RC Deportivo La Coruña", 15th in La Liga.
    165 pixels: its width in Chrome, 149, and the padding of the cell."""
    names = ["Barcelona"] * 14 + ["RC Deportivo La Coruña"]
    _, _, given = shown({"team_name": names, "points": 1}, {"team_name": "Team", "points": "Pts"})
    assert given["column_config"].keys() == {"Team"}
    assert 165 <= given["column_config"]["Team"]["width"] <= 200


def test_every_column_of_names_has_the_width_of_its_longest(shown):
    names = {"team_name": "Team", "opponent_name": "Opponent", "player_name": "Player"}
    data = {column: ["A", "B" * (10 * n)] for n, column in enumerate(names, start=1)}
    _, _, given = shown(data | {"points": 1}, names | {"points": "Pts"})
    widths = {name: column["width"] for name, column in given["column_config"].items()}
    assert widths == {"Team": 99, "Opponent": 174, "Player": 249}


@pytest.mark.parametrize(("rows", "height"), [(20, "content"), (21, "auto")])
def test_a_table_of_a_whole_league_shows_all_rows_and_a_longer_one_scrolls(shown, rows, height):
    _, _, given = shown({"points": range(rows)}, {"points": "Pts"})
    assert given["height"] == height


def test_a_column_without_any_value_is_shown(shown):
    rows, _, _ = shown({"rolling5_xg_difference": [None, None]}, {"rolling5_xg_difference": "xGD"})
    assert rows == [["–"], ["–"]]
