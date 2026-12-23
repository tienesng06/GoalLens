"""Dashboard pages on the synthetic fixtures, through Streamlit's AppTest (M3).

Every page runs through the entry point, as in the browser: AppTest.switch_page goes through
st.navigation because the page files are not in a folder named pages/ (see app/streamlit_app.py).
The frame's messages are also tested on a small page of their own.
"""

import json
import re
from dataclasses import astuple
from pathlib import Path

import pytest
import streamlit as st
from sqlalchemy import text
from streamlit.testing.v1 import AppTest

from components.theme import PALETTES
from goallens.config import get_settings
from goallens.db import repository
from tests.integration.test_repository import (
    add_run,
    insert_result,
    undo_results,  # noqa: F401  (fixture)
)

pytestmark = pytest.mark.integration

APP = Path(__file__).parents[2] / "app"
PAGES = sorted(p.name for p in (APP / "views").glob("*.py"))


def forget():
    """Settings and Streamlit caches outlive a test; drop them."""
    get_settings.cache_clear()
    st.cache_data.clear()
    st.cache_resource.clear()


@pytest.fixture(autouse=True)
def use_test_database(monkeypatch, test_db_url):
    monkeypatch.setenv("POSTGRES_DB", test_db_url.database)
    forget()
    yield
    forget()


def run_page(name, theme=None) -> AppTest:
    app = AppTest.from_file(str(APP / "streamlit_app.py"), default_timeout=30)
    app.context["theme"] = theme
    app.run()
    app.switch_page(f"views/{name}").run()
    assert not app.exception
    return app


def frame_script():
    import streamlit as st

    from components.common import page_frame, read
    from goallens.db import repository

    def page():
        read(repository.coverage)
        st.title("page content")

    page_frame(page)


def run_frame() -> AppTest:
    app = AppTest.from_function(frame_script, default_timeout=30).run()
    assert not app.exception
    return app


def words(elements) -> str:
    return "\n".join(e.value for e in elements)


def shown_names(app) -> list[list[str]]:
    return [list(d.value.columns) for d in app.dataframe]


def everything(app) -> str:
    """All text on the page, labels and table headers included."""
    parts = [words(e) for e in (app.markdown, app.caption, app.info, app.warning, app.error)]
    parts += [m.label for m in app.metric] + [name for t in shown_names(app) for name in t]
    return "\n".join(parts)


COLOUR_KEYS = {
    "color",
    "fill",
    "stroke",
    "symbolFillColor",
    "symbolStrokeColor",
    "labelColor",
    "titleColor",
}


def chart_colours(node) -> set[str]:
    """Every colour written in a Vega-Lite spec: on marks, in legends and in colour scales."""
    if isinstance(node, list):
        return set().union(*map(chart_colours, node))
    if not isinstance(node, dict):
        return set()
    found = set().union(*map(chart_colours, node.values()))
    for key in COLOUR_KEYS & node.keys():
        value = node[key]
        if isinstance(value, str):
            found.add(value)
        elif isinstance(value, dict):  # an encoding
            found.update((value.get("scale") or {}).get("range", []))
    return found


def assert_only_the_theme_changes(name) -> int:
    """Same words and numbers in both themes, each chart in its own colours. Returns the charts."""
    light, dark = run_page(name, "light"), run_page(name, "dark")
    assert everything(light) == everything(dark)
    assert [m.value for m in light.metric] == [m.value for m in dark.metric]
    assert [d.value.to_csv() for d in light.dataframe] == [d.value.to_csv() for d in dark.dataframe]
    charts = [[c.proto.spec for c in app.get("vega_lite_chart")] for app in (light, dark)]
    for theme, specs in zip(("light", "dark"), charts, strict=True):
        for spec in specs:
            used = chart_colours(json.loads(spec))
            assert used and used <= {*astuple(PALETTES[theme]), "transparent"}
    for old, new in zip(astuple(PALETTES["light"]), astuple(PALETTES["dark"]), strict=True):
        charts[0] = [spec.replace(old, new) for spec in charts[0]]
    assert charts[0] == charts[1]
    return len(charts[0])


# Frame


def test_frame_shows_attribution_and_the_page(built):
    app = run_frame()
    assert "StatsBomb Open Data" in words(app.sidebar.markdown)
    assert app.title[0].value == "page content"
    assert not app.error and not app.main.warning


def test_frame_explains_a_lost_connection(built, monkeypatch):
    monkeypatch.setenv("POSTGRES_PORT", "1")
    forget()
    app = run_frame()
    assert "make up" in words(app.error)
    assert "StatsBomb Open Data" in words(app.sidebar.markdown)
    assert not app.title


def test_frame_explains_missing_marts(built, engine):
    with engine.begin() as conn:
        conn.execute(text("ALTER SCHEMA marts RENAME TO marts_away"))
    try:
        app = run_frame()
    finally:
        with engine.begin() as conn:
            conn.execute(text("ALTER SCHEMA marts_away RENAME TO marts"))
    assert "make transform" in words(app.main.warning)
    assert not app.title


def test_frame_reports_a_build_without_results(built, engine, undo_results):  # noqa: F811
    with engine.begin() as conn:
        insert_result(conn)
    app = run_frame()
    assert "Build core gần nhất" in words(app.error)
    assert "không biết bảng nào" in words(app.error)
    assert "Marts chưa được build lại" in words(app.main.warning)
    assert app.title[0].value == "page content"


def test_frame_warns_about_a_load_newer_than_the_build(built, engine, undo_results):  # noqa: F811
    with engine.begin() as conn:
        add_run(conn, "success")
    assert "load mới hơn build" in words(run_frame().main.warning)


@pytest.mark.parametrize("name", PAGES)
def test_every_page_is_in_the_frame(built, monkeypatch, name):
    logos = []
    monkeypatch.setattr(st, "logo", lambda image, **_: logos.append(Path(image).name))
    title = "GoalLens" if name == "overview.py" else name[:-3].replace("_", " ").title()
    app = run_page(name)
    assert app.title[0].value == title
    assert "StatsBomb Open Data" in words(app.sidebar.markdown)
    assert app.sidebar.get("image") and not app.sidebar.warning
    assert app.get("bidi_component")  # follow_theme; its JavaScript does not run here
    assert set(logos) == {"goallens_logo_light.png"}
    monkeypatch.setenv("POSTGRES_PORT", "1")
    forget()
    logos.clear()
    app = run_page(name, "dark")
    assert "make up" in words(app.error)
    assert "StatsBomb Open Data" in words(app.sidebar.markdown)
    assert app.get("bidi_component")
    assert set(logos) == {"goallens_logo_dark.png"}


# Pages, sparse season


def test_overview_names_the_xg_source_and_the_partial_season(built):
    app = run_page("overview.py")
    assert "xG (StatsBomb, tạm thời)" in words(app.info)
    assert "không đủ trận" in words(app.warning)
    assert app.metric[2].value == "6"


def test_match_explorer_filters_shots(built):
    app = run_page("match_explorer.py")
    app.selectbox[1].select(9000002).run()
    assert len(app.dataframe[-1].value) == 3
    assert "tọa độ ngoài sân (120.2; 1)" in words(app.caption)

    app.selectbox[2].select("Home FC").run()
    assert app.dataframe[-1].value["Cầu thủ"].tolist() == ["Player 1007", "Player 2016"]
    app.multiselect[0].select("Corner").run()
    assert app.dataframe[-1].value["Cầu thủ"].tolist() == ["Player 1007"]

    app.selectbox[2].select("Away FC").run()
    assert not app.exception


def test_a_sparse_season_shows_player_shots_but_no_season_totals(built):
    app = run_page("player_analysis.py")
    assert "Chỉ gồm 2 trận đã nạp" in words(app.warning)
    assert not app.metric
    pick(app.selectbox[1], "Player 2016 — Home FC").run()
    assert app.dataframe[-1].value["Đội"].tolist() == ["Home FC"]
    pick(app.selectbox[1], "Player 2016 — Away FC").run()
    assert "Không có cú sút nào" in words(app.info)


@pytest.mark.parametrize("name", ["club_analysis.py", "league_analysis.py"])
def test_club_and_league_pages_say_why_a_season_is_missing(built, name):
    app = run_page(name)
    assert "Chưa có mùa nào đủ trận" in app.info[0].value
    assert "**Premier League 2015/2016** không khả dụng: quá ít trận" in app.info[1].value
    assert not app.selectbox


@pytest.mark.parametrize(
    ("name", "kind"),
    [("overview.py", "warning"), ("club_analysis.py", "info"), ("league_analysis.py", "info")],
)
def test_a_league_name_that_starts_with_a_number_is_not_a_list(built, engine, name, kind):
    """Markdown turns "1. Bundesliga" at the start of a message into a numbered list."""
    rename = text(
        "UPDATE marts.mart_coverage SET competition_name = :name WHERE matches_loaded > 0"
    )
    with engine.begin() as conn:
        conn.execute(rename, {"name": "1. Bundesliga"})
    try:
        forget()
        messages = [m.value for m in getattr(run_page(name), kind) if "Bundesliga" in m.value]
    finally:
        with engine.begin() as conn:
            conn.execute(rename, {"name": "Premier League"})
    assert len(messages) == 1
    assert not re.match(r"\s*\d+[.)]\s", messages[0])


def test_data_quality_shows_every_test(built, engine):
    app = run_page("data_quality.py")
    shown = app.dataframe[1].value
    assert len(shown) == len(repository.latest_build(engine))
    row = shown[shown["Tên"] == "assert_score_reconciles"]
    assert row["Model"].tolist() == ["nhiều model"]


# Pages, full season (from here on the fixture season is full)


def pick(selectbox, label):
    """Select by the text the user sees."""
    return selectbox.set_value(selectbox.options.index(label))


def test_player_page_shows_both_teams_of_a_player(full_season):
    app = run_page("player_analysis.py")
    pick(app.selectbox[1], "Player 2016 — Home FC").run()
    assert not app.exception
    assert "Mùa này cũng đá cho Away FC" in words(app.info)
    per_90 = app.dataframe[0].value
    assert sorted(zip(per_90["Đội"], per_90["Cú sút"], strict=True)) == [
        ("Away FC", 0),
        ("Home FC", 1),
    ]
    assert "Mẫu nhỏ" in words(app.warning)
    assert "Chỉ gồm" not in words(app.warning)


def test_club_page_follows_the_chosen_club(full_season):
    app = run_page("club_analysis.py")
    assert app.metric[0].value == "1"  # Away FC, first by name
    app.selectbox[1].select(101).run()
    assert not app.exception
    assert app.metric[0].value == "4"
    sides = app.dataframe[0].value
    assert sides["Bàn − xG"].round(2).tolist() == [1.48, 0.84]
    assert sides["Cách đọc"].tolist() == ["dương là tốt", "dương là xấu"]


def test_league_page_shows_the_table(full_season):
    app = run_page("league_analysis.py")
    table = app.dataframe[0].value
    assert table["Câu lạc bộ"].tolist() == ["Home FC", "Away FC"]
    assert table["Điểm"].tolist() == [4, 1]


@pytest.mark.parametrize(
    ("name", "charts"),
    [
        ("overview.py", 0),
        ("match_explorer.py", 2),
        ("player_analysis.py", 0),  # the first player has no shot
        ("club_analysis.py", 2),
        ("league_analysis.py", 3),
        ("data_quality.py", 0),
    ],
)
def test_the_theme_changes_colours_only(full_season, name, charts):
    assert assert_only_the_theme_changes(name) == charts


def test_league_page_says_how_ties_are_broken(full_season, engine):
    assert "xét hiệu số, rồi số bàn thắng" in words(run_page("league_analysis.py").caption)
    rule = text("UPDATE marts.mart_league_table SET tiebreak = :rule")
    with engine.begin() as conn:
        conn.execute(rule, {"rule": "head_to_head"})
    try:
        forget()
        assert "trong các trận giữa các đội đó" in words(run_page("league_analysis.py").caption)
    finally:
        with engine.begin() as conn:
            conn.execute(rule, {"rule": "goal_difference"})


def test_pages_name_the_matches_the_source_lacks(full_season, engine):
    names = ("club_analysis.py", "league_analysis.py")
    for name in names:
        assert "Nguồn dữ liệu thiếu" not in words(run_page(name).warning)
    with engine.begin() as conn:
        # The last two are of another league and another season: they must not show here.
        conn.exec_driver_sql(
            "INSERT INTO marts.mart_missing_matches VALUES (2, 27, 'Away FC', 'Home FC', 1, 2), "
            "(7, 27, 'Other FC', 'Else FC', 0, 0), (2, 28, 'Later FC', 'Else FC', 0, 0)"
        )
    try:
        forget()
        for name in names:
            assert "thiếu 1 trận của mùa này: Away FC 1–2 Home FC." in words(run_page(name).warning)
    finally:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM marts.mart_missing_matches"))


def test_league_page_compares_leagues_without_xg(full_season, engine):
    assert "So sánh các giải" not in words(run_page("league_analysis.py").subheader)
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TEMP TABLE another ON COMMIT DROP AS SELECT * FROM marts.mart_league_season"
            )
        )
        conn.execute(
            text(
                "UPDATE another SET competition_id = 99, competition_name = 'Z League', "
                "home_win_rate = 0.5, draw_rate = 0.3, away_win_rate = 0.2"
            )
        )
        conn.execute(text("INSERT INTO marts.mart_league_season SELECT * FROM another"))
    try:
        forget()
        app = run_page("league_analysis.py")
    finally:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM marts.mart_league_season WHERE competition_id = 99"))
    compared = app.dataframe[-1].value
    assert compared["Giải"].tolist() == ["Premier League", "Z League"]
    assert compared["Chuyển hóa (%)"].round(1).tolist() == [66.7, 66.7]
    outcomes = compared[["Thắng nhà (%)", "Hòa (%)", "Thắng khách (%)"]]
    assert outcomes.iloc[1].tolist() == [50, 30, 20]
    assert not [name for name in compared if "xg" in name.lower()]


def test_overview_without_a_successful_load_or_a_recorded_build(built, engine):
    """A failed load keeps the files it finished, and dbt run by hand records no build."""
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE meta.dq_results RENAME TO dq_results_away"))
        conn.execute(text("CREATE TABLE meta.dq_results (LIKE meta.dq_results_away)"))
        conn.execute(
            text("CREATE TABLE meta.runs_away AS SELECT run_id, status FROM meta.pipeline_runs")
        )
        conn.execute(text("UPDATE meta.pipeline_runs SET status = 'failed'"))
    try:
        app = run_page("overview.py")
    finally:
        with engine.begin() as conn:
            conn.execute(text("DROP TABLE meta.dq_results"))
            conn.execute(text("ALTER TABLE meta.dq_results_away RENAME TO dq_results"))
            conn.execute(
                text(
                    "UPDATE meta.pipeline_runs AS r SET status = a.status "
                    "FROM meta.runs_away AS a WHERE a.run_id = r.run_id"
                )
            )
            conn.execute(text("DROP TABLE meta.runs_away"))
    values = {m.label: m.value for m in app.metric}
    assert values["Lần load thành công gần nhất"] == values["Build gần nhất"] == "Chưa có"
