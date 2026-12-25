"""What the five football pages say: Home, Leagues, Clubs, Players and Matches (UI-B).

On the fixture season made full: two teams, two matches. Home FC won the first with the help of an
own goal, and the second was a draw.
"""

import json
import re
from html import unescape

import pytest
from pyarrow import ipc
from sqlalchemy import text

from components.theme import PALETTES
from goallens.db import repository
from tests.integration.test_app import (
    big_numbers,
    bodies,
    forget,
    html_text,
    run_page,
    use_test_database,  # noqa: F401  (fixture)
    words,
)
from tests.integration.test_repository import insert_result, undo_results  # noqa: F401  (fixture)

pytestmark = pytest.mark.integration


def situations(shots) -> list[str]:
    return sorted(set(shots["Situation"]))


def cells(table, style: str) -> set[tuple[int, str]]:
    """The cells of a table on the page that have this style, as (row, column name)."""
    rules = re.findall(r"([^{}]+){([^{}]+)}", table.proto.arrow_data.styler.styles)
    found = {c for on, how in rules if style in how for c in re.findall(r"row(\d+)_col(\d+)", on)}
    return {(int(row), table.value.columns[int(column)]) for row, column in found}


def whole_columns(table, style: str) -> list[str]:
    """The columns where every cell has this style."""
    styled, names = cells(table, style), table.value.columns
    return [c for c in names if all((row, c) in styled for row in range(len(table.value)))]


def links(table) -> list[str]:
    """The columns that open a page: in the green of links, in a table that takes clicks."""
    green = whole_columns(table, PALETTES["light"].green_text)
    return green if table.proto.selection_mode else []


def drawn(chart, mark: str):
    """The data and the encoding of the first layer of a chart with this mark."""
    spec = json.loads(chart.proto.spec)
    layer = next(x for x in spec.get("layer", [spec]) if x["mark"]["type"] == mark)
    name = layer.get("data", spec.get("data"))["name"]
    data = next(d.data.data for d in chart.proto.datasets if d.name == name)
    return ipc.open_stream(data).read_pandas(), layer["encoding"]


@pytest.fixture
def change(engine):
    """Change a table of the marts for one test; it is put back afterwards."""
    kept = []

    def run(table: str, sql: str, **values: object) -> None:
        with engine.begin() as conn:
            if table not in kept:
                conn.execute(text(f"CREATE TABLE public.kept_{table} AS TABLE marts.{table}"))
                kept.append(table)
            conn.execute(text(sql), values)
        forget()

    yield run
    with engine.begin() as conn:
        for table in kept:
            conn.execute(text(f"TRUNCATE marts.{table}"))
            conn.execute(text(f"INSERT INTO marts.{table} TABLE public.kept_{table}"))
            conn.execute(text(f"DROP TABLE public.kept_{table}"))


def copy_row(change, table: str, where: str, **values: object) -> None:
    """Add a row like the one at `where`, with these values instead of its own."""
    change(
        table,
        f"INSERT INTO marts.{table} SELECT (jsonb_populate_record(t, CAST(:new AS jsonb))).* "
        f"FROM marts.{table} AS t WHERE {where}",
        new=json.dumps(values),
    )


def test_data_quality_says_when_the_data_was_loaded_and_built(built, engine, undo_results):  # noqa: F811
    def last_build():
        forget()
        return {m.label: m for m in run_page("data_quality.py").metric}["Last build"]

    app = run_page("data_quality.py")
    assert re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d UTC", app.metric[0].value)
    assert app.metric[0].label == "Last load"
    assert last_build().delta == "Success"
    with engine.begin() as conn:
        insert_result(conn)
    assert last_build().delta == "1 failed"


def test_home_opens_with_football_and_the_best_of_one_league(full_season):
    app = run_page("overview.py")
    assert big_numbers(app) == {"Matches": "2", "Shots": "6", "Goals": "5"}
    assert "2.50 per match, own goals included" in html_text(app)
    assert "GoalLens shows how good every chance was, not only who scored." in html_text(app)
    assert not app.metric  # the model's numbers are on its page, the freshness on Data quality
    assert "a model's estimate of the chance that a shot becomes a goal, not a meas" in words(
        app.info
    )
    assert [link.proto.page for link in app.get("page_link")] == ["model_evaluation"]
    scorers, xgd, wins, coverage = (d.value for d in app.dataframe)
    # Four players scored once: the most minutes first, and nobody without a goal above them.
    assert scorers["Player"].tolist()[:4] == ["Player 1007", "Player 1010", "Player 2012", "Özil"]
    assert scorers["Goals"].tolist() == [1, 1, 1, 1, 0]
    assert xgd["Team"].tolist() == ["Away FC", "Home FC"] and xgd["xGD"].iloc[0] > 0
    assert xgd["Pos"].tolist() == [2, 1]
    assert wins["Match"].tolist() == ["Home FC 2–1 Away FC"]  # the other match was a draw
    assert coverage["Coverage"].tolist() == ["Full season"]


def test_the_biggest_wins_count_away_wins_and_put_more_goals_first(full_season, change):
    for match_id, home, away in ((9000003, 0, 3), (9000004, 3, 2)):
        copy_row(
            change,
            "mart_match_summary",
            "match_id = 9000001 AND is_home",
            match_id=match_id,
            match_date="2016-05-01",
            goals=home,
            goals_against=away,
        )
    wins = run_page("overview.py").dataframe[2]
    # The last two were won by one goal: the later match had more goals.
    assert wins.value["Match"].tolist() == [
        "Home FC 0–3 Away FC",
        "Home FC 3–2 Away FC",
        "Home FC 2–1 Away FC",
    ]


def test_the_tables_of_home_open_what_they_name(full_season):
    tables = run_page("overview.py", "light").dataframe
    assert [links(t) for t in tables] == [["Player", "Team"], ["Team"], ["Match", "Date"], []]


def test_home_gives_the_time_of_the_last_change(full_season, engine, undo_results):  # noqa: F811
    with engine.begin() as conn:
        insert_result(conn, resource_type="model", status="success")
        conn.execute(
            text(
                "UPDATE meta.dq_results SET executed_at = '2036-01-02 03:04+00' "
                "WHERE id = (SELECT max(id) FROM meta.dq_results)"
            )
        )
    forget()
    assert "Data updated: 2036-01-02 03:04 UTC." in words(run_page("overview.py").caption)


def test_the_tables_of_home_have_room_for_the_longest_names(full_season, change):
    """On a screen of 1440 pixels the page is 978 wide, with 16 between two columns. Only a browser
    measures text; this adds up the widths that show_table sets, and 66 for a number."""
    change(
        "mart_player_season",
        "UPDATE marts.mart_player_season SET player_name = 'Javier Hernández Balcázar', "
        "player_nickname = NULL, team_name = 'Olympique de Marseille'",
    )
    change(
        "mart_league_table",
        "UPDATE marts.mart_league_table SET team_name = 'Olympique de Marseille'",
    )
    app = run_page("overview.py")
    checked = []
    for column in app.columns:
        for table in column.dataframe:
            given = json.loads(table.proto.columns)
            needed = sum(given.get(c, {}).get("width") or 66 for c in table.value)
            checked.append(list(table.value))
            assert needed <= (978 + 16) * column.weight - 16, (checked[-1], needed)
    assert checked == [["Player", "Team", "Goals"], ["Team", "xGD", "Pos"]]


@pytest.fixture
def one_club(full_season, change):
    """The full season as if only the matches of Home FC were loaded, like Leverkusen's."""
    change("mart_coverage", "UPDATE marts.mart_coverage SET coverage_class = 'single_club'")
    change("mart_club_season", "DELETE FROM marts.mart_club_season WHERE team_id = 102")
    change("mart_league_table", "DELETE FROM marts.mart_league_table")
    change("mart_league_season", "DELETE FROM marts.mart_league_season")


def test_a_club_without_its_league_has_no_position(one_club):
    app = run_page("club_analysis.py")
    assert "No league table" in html_text(app) and "Position" not in html_text(app)
    assert big_numbers(app)["W – D – L"] == "1 – 1 – 0"
    home = run_page("overview.py")
    assert "Covers only the 2 loaded matches" in words(home.warning)
    assert "One club only (Home FC)" in home.dataframe[-1].value["Coverage"].tolist()
    assert "Needs a full season" in words(home.info)


def test_the_league_table_is_full_or_short(full_season):
    app = run_page("league_analysis.py")
    assert [tab.label for tab in app.tabs] == ["Table", "xG analysis"]  # one league: no comparison
    assert list(big_numbers(app)) == [
        "Goals per match",
        "Shots per match",
        "xG (StatsBomb, temporary) per match",
    ]
    full = app.dataframe[0].value
    assert " ".join(full) == "Pos Team Pl W D L GF GA GD Pts Last 5 xGD xG rank vs xG"
    assert full["Last 5"].tolist() == ["W D", "L D"]
    app.segmented_control[0].select("Short").run()
    assert " ".join(app.dataframe[0].value) == "Pos Team Pl W GD Pts"


def test_the_league_band_and_table_say_which_number_is_which(full_season):
    app = run_page("league_analysis.py", "light")
    assert list(big_numbers(app).values()) == ["2.50", "3.0", "0.84"]
    assert links(app.dataframe[0]) == ["Team"]
    assert whole_columns(app.dataframe[0], "font-weight: 700") == ["Pts"]


def test_another_league_keeps_the_open_tab(full_season, change):
    """The browser keeps the tab of a container with the same id. Ligue 1 has a warning above the
    tabs, which moves them: without a key that made them new ones, with the first tab open."""

    def tabs_id():
        blocks = run_page("league_analysis.py").main
        return next(b.proto.id for b in blocks if b.type == "tab_container")

    without = tabs_id()
    change(
        "mart_missing_matches",
        "INSERT INTO marts.mart_missing_matches VALUES (2, 27, 'Away FC', 'Home FC', 1, 2)",
    )
    assert without and tabs_id() == without


# xG, xGA, G − xG and GA − xGA of eight clubs. The first two are in the middle of the scatter plot.
EIGHT = {
    101: (50, 50, 1.5, -2.5),
    102: (51, 49, -3.5, 4.5),
    103: (80, 50, 5.5, 6.5),
    104: (20, 50, -7.5, -8.5),
    105: (50, 80, 9.5, -10.5),
    106: (50, 20, -11.5, 12.5),
    107: (75, 75, 13.5, 14.5),
    108: (25, 25, -15.5, -16.5),
}


@pytest.fixture
def eight_clubs(full_season, change):
    names = {}
    for club, (xg, xga, gap, gap_against) in EIGHT.items():
        names[club] = {101: "Home FC", 102: "Away FC"}.get(club, f"Club {club}")
        if club > 102:
            new = {"team_id": club, "team_name": names[club]}
            for table in ("mart_league_table", "mart_club_season"):
                copy_row(change, table, "team_id = 101", **new)
            copy_row(change, "mart_club_match_trend", "team_id = 101", team_id=club)
        change(
            "mart_league_table",
            "UPDATE marts.mart_league_table SET xg_for = :xg, xg_against = :xga "
            "WHERE team_id = :club",
            club=club,
            xg=xg,
            xga=xga,
        )
        change(
            "mart_club_season",
            "UPDATE marts.mart_club_season SET goals_minus_xg = :gap, "
            "goals_against_minus_xga = :gap_against WHERE team_id = :club",
            club=club,
            gap=gap,
            gap_against=gap_against,
        )
    return names


def test_the_scatter_plot_names_the_clubs_far_from_the_average(eight_clubs):
    scatter = run_page("league_analysis.py").get("vega_lite_chart")[0]
    named, _ = drawn(scatter, "text")
    dots, _ = drawn(scatter, "circle")
    assert sorted(named["team_name"]) == [f"Club {n}" for n in range(103, 109)]
    assert len(dots) == 8


def test_each_gap_chart_shows_its_own_gap_on_the_right_side(eight_clubs):
    charts = run_page("league_analysis.py").get("vega_lite_chart")[1:]
    of_each = [("G − xG", "xG", 2), ("GA − xGA", "xGA", 3)]
    for chart, (title, other, at) in zip(charts, of_each, strict=True):
        data, encoding = drawn(chart, "bar")
        assert encoding["x"]["title"] == title
        shown = data.set_index("team_name")[[encoding["x"]["field"], "side"]]
        assert dict(zip(shown.index, shown.itertuples(index=False, name=None), strict=True)) == {
            eight_clubs[club]: (v[at], f"{'More' if v[at] > 0 else 'Fewer'} than {other}")
            for club, v in EIGHT.items()
        }


def test_last_5_are_the_latest_five_the_oldest_first(full_season, engine):
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO marts.mart_club_match_trend (competition_id, season_id, team_id, "
                "match_number, points) VALUES (2, 27, 101, 3, 0), (2, 27, 101, 4, 0), "
                "(2, 27, 101, 5, 3), (2, 27, 101, 6, 1)"
            )
        )
    try:
        table = repository.league_table(engine, 2, 27).set_index("team_id")
    finally:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM marts.mart_club_match_trend WHERE match_number > 2"))
    assert table["last_5"].to_dict() == {101: "D L L W D", 102: "L D"}  # won the first of six


def test_the_missing_matches_stand_above_the_tabs(full_season, engine):
    with engine.begin() as conn:
        conn.exec_driver_sql(
            "INSERT INTO marts.mart_missing_matches VALUES (2, 27, 'Away FC', 'Home FC', 1, 2)"
        )
    try:
        forget()
        app = run_page("league_analysis.py")
    finally:
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM marts.mart_missing_matches"))
    assert "1 match missing" in words(app.warning)
    assert not any(tab.warning for tab in app.tabs)


def test_the_goals_and_xg_charts_have_a_colour_for_each_side_of_zero(full_season):
    app = run_page("league_analysis.py", "light")
    assert "**Scored more / fewer than xG**" in words(app.markdown)
    assert "**Conceded more / fewer than xGA**" in words(app.markdown)
    specs = [json.loads(c.proto.spec) for c in app.get("vega_lite_chart")]
    colours = [s["encoding"]["color"]["scale"] for s in specs if "encoding" in s]
    blue, orange = PALETTES["light"].blue, PALETTES["light"].orange
    assert [c["range"] for c in colours] == [[blue, orange]] * 2
    assert [c["domain"] for c in colours] == [
        ["More than xG", "Fewer than xG"],
        ["More than xGA", "Fewer than xGA"],
    ]


@pytest.mark.parametrize(
    ("club", "position", "venues", "scores", "results"),
    [
        ("101", "Position 1 of 2", ["H", "H"], ["2–1", "1–1"], ["W", "D"]),
        ("102", "Position 2 of 2", ["A", "A"], ["1–2", "1–1"], ["L", "D"]),
    ],
)
def test_club_results_are_told_from_the_side_of_the_club(
    full_season, club, position, venues, scores, results
):
    app = run_page("club_analysis.py", club=club)
    assert position in html_text(app)
    shown = next(d.value for d in app.dataframe if "H/A" in d.value)
    assert shown["H/A"].tolist() == venues
    assert shown["Score"].tolist() == scores
    assert shown["Result"].tolist() == results


def test_the_club_band_and_results_tell_for_from_against(full_season):
    app = run_page("club_analysis.py", "light", club="101")
    assert big_numbers(app) == {
        "Pts": "4",
        "W – D – L": "1 – 1 – 0",
        "GF – GA": "3 – 2",
        "xGD": "-0.6",
    }
    results = next(d for d in app.dataframe if "H/A" in d.value)
    # The same numbers as in the bars of the match, see test_the_bars_compare_the_teams.
    assert results.value[["xG", "xGA"]].iloc[0].round(2).tolist() == [0.45, 0.85]
    assert links(results) == ["Date", "Opponent", "Score"]


def test_the_season_shot_map_opens_with_goals_only(full_season):
    app = run_page("club_analysis.py", club="102")

    def shots():
        sizes = []
        for chart in app.get("vega_lite_chart"):
            data = [ipc.open_stream(d.data.data).read_pandas() for d in chart.proto.datasets]
            sizes += [len(d) for d in data if "result" in d]
        return sizes

    assert shots() == [2, 1]  # the corner goal has no place on the pitch, the own goal is no shot
    app.toggle[0].set_value(True).run()
    assert shots() == [3, 2]
    assert "Goals only." not in words(app.caption)


def test_only_a_small_sample_gets_a_note(full_season, engine):
    change = text("UPDATE marts.mart_player_season SET small_sample = :s WHERE player_id = 1007")
    with engine.begin() as conn:
        conn.execute(change, {"s": False})
    try:
        forget()
        shooters = run_page("club_analysis.py", club="101").dataframe[-1].value
    finally:
        with engine.begin() as conn:
            conn.execute(change, {"s": True})
    notes = shooters.set_index("Player")["Note"]
    assert notes["Player 1010"] == "Small sample" and notes.isna()["Player 1007"]


def test_the_player_band_has_three_numbers_and_puts_non_penalty_first(full_season):
    app = run_page("player_analysis.py", player="2013-102")  # one penalty, scored
    label = "xG (StatsBomb, temporary)"
    assert big_numbers(app) == {"Goals": "1", label: "0.78", "Non-penalty G − xG": "+0.00"}
    band = html_text(app)
    assert "Özil" in band and "0 non-penalty" in band and "with penalties +0.22" in band
    assert "Away FC · 2 apps (0 starts) · 44 min · 1 shots" in band


def test_the_player_page_leads_to_the_club_when_it_has_a_page(full_season, engine):
    def club_links():
        links = run_page("player_analysis.py", player="2013-102").get("page_link")
        return [(link.proto.label, link.proto.page, link.proto.query_string) for link in links]

    assert club_links() == [("Away FC", "club_analysis", "league=2-27&club=102")]
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE public.kept AS TABLE marts.mart_club_season"))
        conn.execute(text("DELETE FROM marts.mart_club_season WHERE team_id = 102"))
    try:
        forget()
        assert club_links() == []
    finally:
        with engine.begin() as conn:
            conn.execute(text("TRUNCATE marts.mart_club_season"))
            conn.execute(text("INSERT INTO marts.mart_club_season TABLE public.kept"))
            conn.execute(text("DROP TABLE public.kept"))


def test_the_situation_filter_changes_the_shots_and_no_total(full_season):
    app = run_page("match_explorer.py", match="9000002")
    options = app.segmented_control[0].options
    assert [getattr(o, "content", o) for o in options] == ["Open play", "Set piece", "Penalty"]
    band, chances = bodies(app), app.dataframe[0].value
    assert situations(app.dataframe[-1].value) == ["Open play", "Set piece"]
    assert "Shot type" in app.dataframe[-1].value  # still tells a direct free kick
    app.segmented_control[0].select("Open play").run()
    assert situations(app.dataframe[-1].value) == ["Open play"]
    assert "All shots (2)" in words(app.subheader)
    assert bodies(app) == band and app.dataframe[0].value.equals(chances)

    app = run_page("player_analysis.py", player="1007-101")  # one shot, from a corner
    band, tables = bodies(app), [d.value for d in app.dataframe]
    app.segmented_control[0].select("Penalty").run()
    assert "No shots." in words(app.info)
    assert bodies(app) == band
    kept = [d.value for d in app.dataframe]
    assert len(tables) == 3 and len(kept) == 2  # per 90 and the biggest chances stay
    assert all(a.equals(b) for a, b in zip(kept, tables, strict=False))


@pytest.mark.parametrize(
    ("match", "home", "score", "away"),
    [
        ("9000001", ["Player 1010 11'", "Own goal 41'"], "2 – 1", ["Özil 86' (pen)"]),
        ("9000002", ["Player 1007 31'"], "1 – 1", ["Player 2012 61'"]),
    ],
)
def test_the_match_band_names_every_goal(full_season, match, home, score, away):
    app = run_page("match_explorer.py", match=match)
    sides = re.search(
        "<h2>Home FC</h2>(.*?)</div><b>(.*?)</b><div><h2>Away FC</h2>(.*?)</div>", bodies(app)[0]
    ).groups()
    assert [unescape(s) for s in re.findall("<p>(.*?)</p>", sides[0])] == home
    assert sides[1] == score
    assert [unescape(s) for s in re.findall("<p>(.*?)</p>", sides[2])] == away
    minutes = app.dataframe[-1].value.query("Result == 'Goal'")["Min"].tolist()
    named = [name for name in home + away if not name.startswith("Own goal")]
    assert sorted(minutes) == sorted(re.search(r"\d+'", name).group() for name in named)


def test_the_bars_compare_the_teams_of_the_match(full_season):
    app = run_page("match_explorer.py", match="9000001")
    rows = [part for part in html_text(app).split("\n")[1].split("|") if part]
    assert [rows[i : i + 3] for i in range(0, len(rows), 3)] == [
        ["0.45", "xG (StatsBomb, temporary)", "0.85"],
        ["0.45", "npxG", "0.07"],
        ["1", "Shots", "2"],
    ]
    # The xG in use is StatsBomb's: there is nothing to explain, and no second row for it.
    assert "GoalLens does not see the goalkeeper" not in words(app.caption)


def test_the_biggest_chances_come_first(full_season):
    app = run_page("match_explorer.py", match="9000001")
    chances = app.dataframe[0].value
    assert chances["Player"].tolist() == ["Özil", "Player 1010", "Player 2010"]
    assert chances["Min"].tolist() == ["86'", "11'", "26'"]


def test_the_tables_of_shots_open_what_they_name(full_season):
    app = run_page("match_explorer.py", "light", match="9000001")
    assert [links(t) for t in app.dataframe] == [["Team", "Player"]] * 2
    app = run_page("player_analysis.py", "light", player="1010-101")
    assert [links(t) for t in app.dataframe] == [[], ["Opponent"], ["Date", "Opponent"]]


def test_three_biggest_chances_of_a_match_and_five_of_a_player(full_season, change):
    for i in range(5):
        copy_row(
            change,
            "mart_match_shots",
            "match_id = 9000001 AND player_id = 1010 AND event_index < 9000",
            event_index=9000 + i,
            xg=0.9 - i / 100,
        )
    chances = run_page("match_explorer.py", match="9000001").dataframe[0].value
    assert chances["xG (StatsBomb, temporary)"].tolist() == [0.9, 0.89, 0.88]
    chances = run_page("player_analysis.py", player="1010-101").dataframe[1].value
    assert len(chances) == 5
