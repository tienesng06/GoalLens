"""What a phone gets: columns that fit, the same pitch, and Python told about the screen."""

import re
from types import SimpleNamespace

import pandas as pd
import pytest

from components import theme
from components.phone import PHONE, fit_columns, text_width
from components.pitch import shot_map
from tests.unit.test_dashboard_components import SHOT


@pytest.fixture
def session(monkeypatch):
    state = {}
    monkeypatch.setattr(theme.st, "session_state", state)
    return state


def test_text_width_is_the_one_chrome_draws():
    """Measured in Chrome, in pixels, in a cell of st.dataframe. The estimate may be 2 too small."""
    measured = {
        "Rémi Gomis": 69.8,
        "Lyon": 28.0,
        "West Bromwich Albion": 131.1,
        "Leighton Baines": 93.5,
        "Mauricio Ricardo Pinilla Ferreira": 185.7,
    }
    for name, pixels in measured.items():
        assert pixels - 2 <= text_width(name) <= pixels + 15, name


def test_columns_are_as_wide_as_their_longest_text():
    widths, two_lines = fit_columns({"Player": ["Luis Suárez", "Neymar"], "Goals": ["40", "24"]})
    assert widths == {
        "Player": round(text_width("Luis Suárez")) + 16,
        "Goals": round(text_width("Goals")) + 16,  # the heading is longer than the numbers
    }
    assert not two_lines


def test_a_long_name_takes_two_lines_and_the_other_columns_keep_their_width():
    match = "Borussia Mönchengladbach 0–5 Bayer Leverkusen"
    widths, two_lines = fit_columns({"Match": [match, "A 1–0 B"], "Date": ["2016-05-14"]})
    assert two_lines
    assert sum(widths.values()) == PHONE
    assert widths["Date"] == round(text_width("2016-05-14")) + 16
    assert widths["Match"] > (text_width(match) + 16) / 2  # or two lines would not hold it


def test_a_table_too_wide_for_two_lines_keeps_its_own_widths():
    assert fit_columns({f"Column {n}": ["a value of some length"] for n in range(6)}) is None


@pytest.mark.parametrize(("letters", "fits"), [(70, True), (72, False)])
def test_two_lines_are_for_a_column_only_a_little_too_wide(letters, fits):
    """541 pixels must lose 34% to fit in 356, and 556 must lose 36%: a line then holds too little
    for words to stay whole."""
    found = fit_columns({"Match": ["n" * letters]})
    assert found == (({"Match": PHONE}, True) if fits else None)


def test_the_browser_tells_python_that_the_screen_is_a_phone(session):
    assert theme.is_phone() is False  # before it has told
    for phone in (True, False):
        session["follow_browser"] = SimpleNamespace(changed={"phone": phone})
        theme._remember_screen()
        assert theme.is_phone() is phone


def test_the_browser_compares_with_what_python_used(session, monkeypatch):
    """The same width in both places, or the page would ask for a rerun for ever or not at all."""
    sent = {}
    monkeypatch.setattr(theme, "current_theme", lambda: "dark")
    monkeypatch.setattr(
        theme.st.components.v2, "component", lambda *_, **__: lambda **given: sent.update(given)
    )
    session["_phone"] = True
    theme.follow_browser()
    assert sent["data"] == {"used": "dark", "phone": True, "query": "(max-width: 640px)"}
    assert sent["on_changed_change"] is theme._remember_screen
    assert f"@media {theme.PHONE_QUERY} {{" in theme.page_style()


def test_only_a_phone_puts_metrics_side_by_side_and_hides_the_toolbar():
    before, phone = theme.page_style().split("@media (max-width: 640px)")
    assert "stElementToolbar" not in before and "st-key-numbers" not in before
    assert re.search(r"stElementToolbar'\] {display: none}", phone)
    assert re.search(r"st-key-numbers'\].*\s*{display: grid;.*minmax\(6rem, 1fr\)", phone)


def lines(chart) -> pd.DataFrame:
    return chart.layer[0].data


def test_the_map_ends_at_the_halfway_line_at_every_width(session):
    shots = pd.DataFrame([SHOT | {"x": 110.0, "y": 10.0}])
    wide = shot_map(shots, "xG")
    session["_phone"] = True
    phone = shot_map(shots, "xG")
    assert lines(wide)["x"].min() == lines(phone)["x"].min() == 60
    # The part of the centre circle on this side: a half, 10 units high and 20 wide.
    circle = lines(phone).query("line == 5")
    assert circle["x"].max() == pytest.approx(70) and circle["x"].min() == pytest.approx(60)
    assert (circle["y"].min(), circle["y"].max()) == pytest.approx((30, 50))
    # 63 units and the legends. At 356 pixels a unit takes 356 / 82 = 4.3: nothing is left empty.
    assert (wide.height, phone.height) == (63 * 5.5 + 185, 63 * 4.25 + 185)


def test_the_boxes_and_the_goal_have_their_real_size(session):
    """StatsBomb's pitch: the penalty area is 18 deep and 44 wide, the goal area 6 and 20."""
    drawn = lines(shot_map(pd.DataFrame([SHOT | {"x": 110.0, "y": 10.0}]), "xG"))
    corners = {n: list(zip(line["x"], line["y"], strict=True)) for n, line in drawn.groupby("line")}
    assert corners[2] == [(120, 18), (102, 18), (102, 62), (120, 62)]
    assert corners[3] == [(120, 30), (114, 30), (114, 50), (120, 50)]
    assert corners[4] == [(120, 36), (122, 36), (122, 44), (120, 44)]


@pytest.mark.parametrize(("x", "bottom", "circle_from"), [(57.0, 55, 55), (40.0, 38, 50)])
def test_a_long_shot_shows_more_of_the_pitch(session, x, bottom, circle_from):
    chart = shot_map(pd.DataFrame([SHOT | {"x": x, "y": 40.0}]), "xG")
    assert lines(chart)["x"].min() == pytest.approx(bottom)
    assert lines(chart).query("line == 5")["x"].min() == pytest.approx(circle_from)
    halfway = lines(chart).query("line == 1")
    assert halfway["x"].tolist() == [60, 60]


def test_a_shot_from_the_goal_line_does_not_draw_beyond_it(session):
    chart = shot_map(pd.DataFrame([SHOT | {"x": 1.0, "y": 40.0}]), "xG")
    assert lines(chart)["x"].min() == 0
