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


@pytest.fixture
def one_club(full_season, engine):
    """The full season as if only the matches of Home FC were loaded, like Leverkusen's."""
    tables = ("mart_coverage", "mart_club_season", "mart_league_table", "mart_league_season")
    with engine.begin() as conn:
        for table in tables:
            conn.execute(text(f"CREATE TABLE public.kept_{table} AS TABLE marts.{table}"))
        conn.execute(text("UPDATE marts.mart_coverage SET coverage_class = 'single_club'"))
        conn.execute(text("DELETE FROM marts.mart_club_season WHERE team_id = 102"))
        conn.execute(text("DELETE FROM marts.mart_league_table"))
        conn.execute(text("DELETE FROM marts.mart_league_season"))
    forget()
    yield
    with engine.begin() as conn:
        for table in tables:
            conn.execute(text(f"TRUNCATE marts.{table}"))
            conn.execute(text(f"INSERT INTO marts.{table} TABLE public.kept_{table}"))
            conn.execute(text(f"DROP TABLE public.kept_{table}"))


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
