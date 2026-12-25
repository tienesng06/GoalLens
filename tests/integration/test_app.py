"""Dashboard pages on the synthetic fixtures, through Streamlit's AppTest (M3).

Every page runs through the entry point, as in the browser: AppTest.switch_page goes through
st.navigation because the page files are not in a folder named pages/ (see app/streamlit_app.py).
The frame's messages are also tested on a small page of their own.
"""

import json
import re
from dataclasses import astuple
from html import unescape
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
TITLES = {
    "overview.py": "GoalLens",
    "league_analysis.py": "Leagues",
    "club_analysis.py": "Clubs",
    "player_analysis.py": "Players",
    "match_explorer.py": "Matches",
    "model_evaluation.py": "xG model",
    "data_quality.py": "Data quality",
}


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


def run_page(name, theme=None, **choices) -> AppTest:
    app = AppTest.from_file(str(APP / "streamlit_app.py"), default_timeout=30)
    app.context["theme"] = theme
    for key, value in choices.items():
        app.session_state[key] = value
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


def bodies(app) -> list[str]:
    """The HTML on the page: the band, and the bars that compare two teams. Not the style."""
    return [h.proto.body for h in app.get("html") if not h.proto.body.startswith("<style>")]


def html_text(app) -> str:
    return "\n".join(unescape(re.sub("<[^>]+>", "|", body)) for body in bodies(app))


def big_numbers(app) -> dict[str, str]:
    """The large numbers in the band, by label."""
    found = re.findall("<span>([^<]*)</span><b>([^<]*)</b><small>", "".join(bodies(app)))
    return {unescape(label): unescape(value) for label, value in found}


def everything(app) -> str:
    """All text on the page, labels, tooltips and table headers included."""
    parts = [words(e) for e in (app.markdown, app.caption, app.info, app.warning, app.error)]
    parts += [c.help for c in app.caption] + [html_text(app)]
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
    assert "StatsBomb Open Data" in words(app.main.markdown)
    assert app.title[0].value == "page content"
    assert not app.error and not app.main.warning


def test_frame_explains_a_lost_connection(built, monkeypatch):
    monkeypatch.setenv("POSTGRES_PORT", "1")
    forget()
    app = run_frame()
    assert "make up" in words(app.error)
    assert "StatsBomb Open Data" in words(app.main.markdown)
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
    assert "The latest core build" in words(app.error)
    assert "not known which tables changed" in words(app.error)
    assert "The marts were not rebuilt" in words(app.main.warning)
    assert app.title[0].value == "page content"


def test_frame_warns_about_a_load_newer_than_the_build(built, engine, undo_results):  # noqa: F811
    with engine.begin() as conn:
        add_run(conn, "success")
    assert "A load is newer than the latest build" in words(run_frame().main.warning)


@pytest.mark.parametrize("name", PAGES)
def test_every_page_is_in_the_frame(built, monkeypatch, name):
    logos = []
    monkeypatch.setattr(st, "logo", lambda image, **_: logos.append(Path(image).name))
    app = run_page(name)
    assert app.title[0].value == TITLES[name]
    assert "StatsBomb Open Data" in words(app.main.markdown)
    assert app.main.get("image") and not app.sidebar.warning
    assert app.get("bidi_component")  # follow_browser; its JavaScript does not run here
    assert set(logos) == {"goallens_logo_light.png"}
    monkeypatch.setenv("POSTGRES_PORT", "1")
    forget()
    logos.clear()
    app = run_page(name, "dark")
    assert "make up" in words(app.error)
    assert "StatsBomb Open Data" in words(app.main.markdown)
    assert app.get("bidi_component")
    assert set(logos) == {"goallens_logo_dark.png"}


# Pages, sparse season


def test_overview_names_the_xg_source_and_the_partial_season(built):
    app = run_page("overview.py")
    assert "xG (StatsBomb, temporary)" in words(app.info)
    assert "is incomplete" in words(app.warning)
    assert big_numbers(app)["Shots"] == "6"


def test_home_shows_no_season_figures_of_a_sparse_season(built):
    app = run_page("overview.py")
    assert "Covers only the 2 loaded matches" in words(app.warning)
    assert "Too few matches for season figures" in words(app.info)
    assert "Needs a full season" in words(app.info)
    assert list(app.dataframe[0].value) == ["Match", "Date"]


def test_match_explorer_filters_shots(built):
    app = run_page("match_explorer.py")
    app.selectbox[2].select("9000002").run()
    assert len(app.dataframe[-1].value) == 3
    assert "off the pitch, not drawn but counted in goals and xG: 1 at (120.2; 1)" in words(
        app.caption
    )

    app.selectbox[3].select("Home FC").run()
    assert app.dataframe[-1].value["Player"].tolist() == ["Player 1007", "Player 2016"]
    app.segmented_control[0].select("Set piece").run()
    assert app.dataframe[-1].value["Player"].tolist() == ["Player 1007"]

    app.selectbox[3].select("Away FC").run()
    assert not app.exception


def test_a_sparse_season_shows_player_shots_but_no_season_totals(built):
    app = run_page("player_analysis.py")
    assert "Covers only the 2 loaded matches" in words(app.warning)
    assert not app.metric and not big_numbers(app)
    pick(app.selectbox[2], "2016-101", "Player 2016 — Home FC").run()
    assert "Shots for Home FC" in words(app.markdown)
    assert app.dataframe[-1].value["Opponent"].tolist() == ["Away FC"]
    pick(app.selectbox[2], "2016-102", "Player 2016 — Away FC").run()
    assert "No shots." in words(app.info)


@pytest.mark.parametrize("name", ["club_analysis.py", "league_analysis.py"])
def test_club_and_league_pages_say_why_a_season_is_missing(built, name):
    app = run_page(name)
    assert "No season has enough matches" in app.info[0].value
    assert "**Premier League 2015/2016** is not available: too few matches" in app.info[1].value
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
    row = shown[shown["Name"] == "assert_score_reconciles"]
    assert row["Model"].tolist() == ["several models"]


# Pages, full season (from here on the fixture season is full)


def pick(selectbox, value, label):
    """Select by id, which must be on offer under the text the user sees."""
    assert label in selectbox.options
    return selectbox.set_value(value)


def test_player_page_shows_both_teams_of_a_player(full_season):
    app = run_page("player_analysis.py")
    pick(app.selectbox[2], "2016-101", "Player 2016 — Home FC").run()
    assert not app.exception
    assert "Also played for Away FC this season" in words(app.info)
    assert "One column per team, not added up." in words(app.info)
    per_90 = app.dataframe[0].value
    assert per_90.loc["Shots (total)"].to_dict() == {"Home FC": 1, "Away FC": 0}
    assert list(per_90) == ["Home FC", "Away FC"]  # the chosen team first
    assert "Small sample" in words(app.warning)
    assert "Covers only" not in words(app.warning)


def test_club_page_follows_the_chosen_club(full_season):
    app = run_page("club_analysis.py")
    assert big_numbers(app)["Pts"] == "1"  # Away FC, first by name
    app.selectbox[1].select("101").run()
    assert not app.exception
    assert big_numbers(app)["Pts"] == "4"
    sides = app.dataframe[0].value
    assert sides["G − xG"].round(2).tolist() == [1.48, 0.84]
    assert "**Attack:** scored 1.48 more than expected" in words(app.markdown)
    assert "**Defence:** conceded 0.84 more than expected" in words(app.markdown)


def test_league_page_shows_the_table(full_season):
    app = run_page("league_analysis.py")
    table = app.dataframe[0].value
    assert table["Team"].tolist() == ["Home FC", "Away FC"]
    assert table["Pts"].tolist() == [4, 1]


@pytest.mark.parametrize(
    ("name", "limit"),
    [
        ("player_analysis.py", "G − xG over one season is mostly luck"),
        ("player_analysis.py", "Per 90 uses real time played"),
        ("club_analysis.py", "G − xG over one season is mostly luck"),
        ("league_analysis.py", "Goals minus xG over one season is mostly luck"),
        ("match_explorer.py", "own goals in the team's favour, which have no xG"),
        ("match_explorer.py", "not the score and the figures above"),
        ("player_analysis.py", "not the totals of the season"),
        ("league_analysis.py", "Last 5: the oldest match first, the latest on the right"),
        ("league_analysis.py", "places higher (▲) or lower (▼) in the table than on xG"),
        ("club_analysis.py", "Own goals excluded"),
        ("club_analysis.py", "Goals only."),
        ("overview.py", "Goals for one team. Level on goals: most minutes first."),
        ("overview.py", "Same margin: more goals first, then the earlier match."),
        ("overview.py", "xGD: xG minus the opponents' xG."),
        ("match_explorer.py", "npxG is xG without penalties"),
        ("match_explorer.py", "Penalties are a group of their own. Throw-ins count as open play."),
        ("player_analysis.py", "Penalties are a group of their own. Throw-ins count as open play."),
        ("player_analysis.py", "It does not prove finishing skill"),
        ("club_analysis.py", "Score: Away FC first, at home (H) and away (A)."),
        ("league_analysis.py", "Named: the 6 clubs farthest from it"),
        ("league_analysis.py", "Top right: many chances created, few allowed"),
    ],
)
def test_the_limits_of_the_figures_are_on_the_page(full_season, name, limit):
    """As text, not only in a tooltip."""
    assert limit in words(run_page(name).caption)


@pytest.mark.parametrize(
    ("name", "charts"),
    [
        ("overview.py", 0),
        ("match_explorer.py", 2),
        ("player_analysis.py", 1),
        ("club_analysis.py", 2),
        ("league_analysis.py", 3),
        ("data_quality.py", 0),
    ],
)
def test_the_theme_changes_colours_only(full_season, name, charts):
    assert assert_only_the_theme_changes(name) == charts


def test_league_page_says_how_ties_are_broken(full_season, engine):
    assert "separated by goal difference, then goals scored" in words(
        run_page("league_analysis.py").caption
    )
    rule = text("UPDATE marts.mart_league_table SET tiebreak = :rule")
    with engine.begin() as conn:
        conn.execute(rule, {"rule": "head_to_head"})
    try:
        forget()
        assert "in the matches between those teams" in words(run_page("league_analysis.py").caption)
    finally:
        with engine.begin() as conn:
            conn.execute(rule, {"rule": "goal_difference"})


def test_pages_name_the_matches_the_source_lacks(full_season, engine):
    names = ("club_analysis.py", "league_analysis.py")
    for name in names:
        assert "missing from the source" not in words(run_page(name).warning)
    with engine.begin() as conn:
        # The last two are of another league and another season: they must not show here.
        conn.exec_driver_sql(
            "INSERT INTO marts.mart_missing_matches VALUES (2, 27, 'Away FC', 'Home FC', 1, 2), "
            "(7, 27, 'Other FC', 'Else FC', 0, 0), (2, 28, 'Later FC', 'Else FC', 0, 0)"
        )
    try:
        forget()
        for name in names:
            assert "1 match missing from the source: Away FC 1–2 Home FC." in words(
                run_page(name).warning
            )
    finally:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM marts.mart_missing_matches"))


def test_league_page_compares_leagues_without_xg(full_season, engine):
    assert "Compare leagues" not in words(run_page("league_analysis.py").subheader)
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
    assert compared["League"].tolist() == ["Premier League", "Z League"]
    assert compared["Shot conversion %"].round(1).tolist() == [66.7, 66.7]
    assert [tab.label for tab in app.tabs] == ["Table", "xG analysis", "Compare leagues"]
    outcomes = compared[["Home win %", "Draw %", "Away win %"]]
    assert outcomes.iloc[1].tolist() == [50, 30, 20]
    assert not [name for name in compared if "xg" in name.lower()]
    assert "No xG here: the model is not validated for every league" in words(app.caption)
    assert "Bold: the highest of each column." in words(app.caption)
    # In bold: both home rates, which are level, but only Z League's higher away rate.
    styles = app.dataframe[-1].proto.arrow_data.styler.styles
    rules = re.findall(r"([^{}]+){([^{}]+)}", styles)
    bold = {
        cell
        for cells, style in rules
        if "bold" in style or "700" in style
        for cell in re.findall(r"row(\d+)_col(\d+)", cells)
    }
    home, away = (str(list(compared).index(name)) for name in ("Home win %", "Away win %"))
    assert {c for c in bold if c[1] in (home, away)} == {
        ("0", home),
        ("1", home),
        ("1", away),
    }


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
        app, home = run_page("data_quality.py"), run_page("overview.py")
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
    assert values["Last load"] == values["Last build"] == "None yet"
    assert "Data updated: not recorded" in words(home.caption)


# Pickers, links and names (UI-A)


def choices(app) -> list[str]:
    """What the pickers show, in their own words."""
    return [box.options[box.index] for box in app.selectbox]


def test_the_choice_is_kept_when_the_page_changes(full_season):
    app = run_page("club_analysis.py")
    app.selectbox[1].select("101").run()
    app.switch_page("views/player_analysis.py").run()
    assert choices(app)[1] == "Home FC"
    assert app.query_params == {"league": "2-27", "club": "101", "player": "1007-101"}
    app.switch_page("views/match_explorer.py").run()
    assert choices(app)[1] == "Home FC"
    app.switch_page("views/league_analysis.py").run()
    assert app.query_params == {"league": "2-27"}  # only what this page shows


def test_a_default_is_not_kept_as_a_choice(full_season):
    """Clubs has no "All clubs": opening it must not replace that choice on the other pages."""
    app = run_page("player_analysis.py", club="all", player="2016-101")
    app.switch_page("views/club_analysis.py").run().run()
    assert choices(app)[1] == "Away FC"
    app.switch_page("views/player_analysis.py").run()
    assert choices(app)[1:] == ["All clubs", "Player 2016 — Home FC"]


def test_an_address_opens_its_choice_and_an_unknown_id_the_default(full_season):
    def opened(**address):
        app = AppTest.from_file(str(APP / "streamlit_app.py"), default_timeout=30).run()
        app.switch_page("views/player_analysis.py")
        app.query_params.update(address)
        app.run()
        assert not app.exception
        return choices(app)

    known = opened(league="2-27", club="101", player="2016-101")
    assert known == ["Premier League 2015/2016", "Home FC", "Player 2016"]
    unknown = opened(league="9-99", club="x", player="1")
    assert unknown[:2] == ["Premier League 2015/2016", "All clubs"]


def test_a_new_address_wins_over_the_earlier_choice(full_season):
    """The browser's Back button changes only the address."""
    app = run_page("club_analysis.py")
    app.selectbox[1].select("101").run()
    app.query_params["club"] = "102"
    assert choices(app.run())[1] == "Away FC"


def test_players_open_on_the_top_scorer_and_are_listed_by_goals(full_season, engine):
    app = run_page("player_analysis.py")
    players = repository.players(engine, 2, 27)
    goals = dict(
        zip(players["player_name"] + " — " + players["team_name"], players["goals"], strict=True)
    )
    listed = [goals[option.split(" (")[0]] for option in app.selectbox[2].options]
    assert len(listed) == len(players) and listed == sorted(listed, reverse=True)
    assert listed[0] > 0 and app.selectbox[2].index == 0
    assert "most goals first" in app.selectbox[2].label


def test_players_level_on_goals_are_listed_by_minutes(full_season, engine):
    players = repository.players(engine, 2, 27)
    figures = dict(
        zip(
            players["player_name"] + " — " + players["team_name"],
            zip(players["goals"], players["minutes_played"], strict=True),
            strict=True,
        )
    )
    options = run_page("player_analysis.py").selectbox[2].options
    listed = [figures[option.split(" (")[0]] for option in options]
    assert len(listed) == len(players) and listed == sorted(listed, reverse=True)


def test_the_club_picker_limits_players_and_matches(full_season):
    app = run_page("player_analysis.py", club="102")
    assert all("Home FC" not in option for option in app.selectbox[2].options)
    everyone = run_page("player_analysis.py")
    assert len(app.selectbox[2].options) < len(everyone.selectbox[2].options)
    for club in ("101", "102"):  # at home in both matches, and away in both
        assert len(run_page("match_explorer.py", club=club).selectbox[2].options) == 2


def test_a_player_is_shown_by_nickname_and_found_by_every_name(full_season, engine):
    players = repository.players(engine, 2, 27).set_index("player_id")
    assert tuple(players.loc[2013, ["player_name", "full_name"]]) == ("Özil", "Player 2013")
    app = run_page("player_analysis.py", club="102", player="2013-102")
    assert choices(app)[2] == "Özil (Ozil, Player 2013)"
    first = repository.match_shots(engine, 9000001)
    assert "Özil" in first["player_name"].tolist() and "Player 2013" not in set(
        first["player_name"]
    )


def test_a_click_in_a_table_opens_the_page_with_the_choice(full_season):
    """AppTest cannot click a cell: this is the second half, after open_link."""
    app = run_page("league_analysis.py")
    app.session_state["_open"] = ("club_analysis", {"league": "2-27", "club": "101"})
    app.run()
    assert app.title[0].value == "Clubs" and choices(app)[1] == "Home FC"


def test_tables_with_links_say_so(full_season, engine):
    app = run_page("league_analysis.py")
    assert "Click a green team to open its page." in words(app.caption)
    results = repository.club_trend(engine, 2, 27, 101)
    assert results["opponent_team_id"].tolist() == [102, 102]
    assert results["match_id"].tolist() == [9000001, 9000002]
