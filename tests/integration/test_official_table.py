"""The tests that compare a full season with its official table, on the two fixture teams (M5).

Home FC (101) has a win and a draw, 3:2; Away FC (102) a draw and a loss.
"""

import json

import pytest
from sqlalchemy import text

from goallens.transform import RUN_RESULTS
from tests.integration.conftest import dbt, rows

pytestmark = pytest.mark.integration

OFFICIAL = "assert_league_table_matches_official"
COMPLETE = "assert_official_table_is_complete"
DECLARED = "assert_missing_matches_are_declared"

AS_LOADED = [(101, 1, 2, 1, 1, 0, 3, 2, 4), (102, 2, 2, 0, 1, 1, 2, 3, 1)]
# With a third match that the source lacks: Away FC 1-2 Home FC.
WITH_THIRD = [(101, 1, 3, 2, 1, 0, 5, 3, 7), (102, 2, 3, 0, 1, 2, 3, 5, 1)]
THIRD = [(102, 101, 1, 2)]
# The same with a draw, Away FC 1-1 Home FC.
WITH_DRAW = [(101, 1, 3, 1, 2, 0, 4, 3, 5), (102, 2, 3, 0, 2, 1, 3, 4, 2)]


def swapped(table):
    first, second = table
    return [(first[0], 2, *first[2:]), (second[0], 1, *second[2:])]


def set_official(conn, competition_id, table):
    conn.exec_driver_sql(
        "DELETE FROM core.official_league_tables WHERE competition_id = %s", (competition_id,)
    )
    for row in table:
        conn.exec_driver_sql(
            "INSERT INTO core.official_league_tables (competition_id, season_id, team_id, "
            "rank, played, won, drawn, lost, goals_for, goals_against, points) "
            "VALUES (%s, 27, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (competition_id, *row),
        )


@pytest.mark.parametrize(
    ("official", "expected_matches", "missing", "failing"),
    [
        (AS_LOADED, 2, [], set()),
        (swapped(AS_LOADED), 2, [], {OFFICIAL}),
        (AS_LOADED[:1], 2, [], {OFFICIAL, COMPLETE}),
        ([], 2, [], {OFFICIAL, COMPLETE}),
        (WITH_THIRD, 3, THIRD, set()),
        (swapped(WITH_THIRD), 3, THIRD, set()),  # rank is not compared when a match is missing
        (WITH_DRAW, 3, [(102, 101, 1, 1)], set()),
        (WITH_THIRD, 3, [(102, 101, 2, 2)], {OFFICIAL}),
        (WITH_THIRD, 3, [], {OFFICIAL, DECLARED}),
        (AS_LOADED, 2, THIRD, {OFFICIAL, DECLARED}),
    ],
    ids=[
        "equal",
        "other rank",
        "club left out",
        "no table",
        "missing match declared",
        "missing match and other rank",
        "missing match was a draw",
        "missing match with a wrong score",
        "missing match not declared",
        "declared but not missing",
    ],
)
def test_official_table_checks(
    full_season, engine, settings, official, expected_matches, missing, failing
):
    season = "competition_id = 2 AND season_id = 27"
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM core.missing_matches"))
        conn.execute(
            text(f"UPDATE core.dim_competition_season SET expected_matches = :n WHERE {season}"),
            {"n": expected_matches},
        )
        set_official(conn, 2, official)
        for row in missing:
            conn.exec_driver_sql(
                "INSERT INTO core.missing_matches VALUES (2, 27, %s, %s, %s, %s)", row
            )
    dbt(settings, "test", "--select", OFFICIAL, COMPLETE, DECLARED)
    results = json.loads(RUN_RESULTS.read_text())["results"]
    status = {r["unique_id"].split(".")[2]: r["status"] for r in results}
    assert status.keys() == {OFFICIAL, COMPLETE, DECLARED}
    assert {name for name, s in status.items() if s != "pass"} == failing


@pytest.fixture
def second_league(full_season, engine):
    """The fixture season once more as league 11, full and with no match missing."""
    copy = (
        "CREATE TEMP TABLE another ON COMMIT DROP AS SELECT * FROM marts.mart_league_table",
        "UPDATE another SET competition_id = 11",
        "INSERT INTO marts.mart_league_table SELECT * FROM another",
        "UPDATE core.dim_competition_season SET coverage_class = 'full' WHERE competition_id = 11",
    )
    undo = (
        "DELETE FROM marts.mart_league_table WHERE competition_id = 11",
        "DELETE FROM core.official_league_tables WHERE competition_id = 11",
        "UPDATE core.dim_competition_season SET coverage_class = 'not_loaded' "
        "WHERE competition_id = 11",
        "DELETE FROM core.missing_matches",
    )
    with engine.begin() as conn:
        for statement in copy:
            conn.execute(text(statement))
    yield
    with engine.begin() as conn:
        for statement in undo:
            conn.execute(text(statement))


@pytest.mark.parametrize(("table", "exit_code"), [(AS_LOADED, 0), (swapped(AS_LOADED), 1)])
def test_a_missing_match_in_one_league_leaves_the_ranks_of_another_compared(
    second_league, engine, settings, table, exit_code
):
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM core.missing_matches"))
        conn.exec_driver_sql("INSERT INTO core.missing_matches VALUES (2, 27, 102, 101, 1, 2)")
        set_official(conn, 2, WITH_THIRD)
        set_official(conn, 11, table)
    assert dbt(settings, "test", "--select", OFFICIAL) == exit_code


def test_the_mart_of_missing_matches_names_home_and_away(full_season, engine, settings):
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM core.missing_matches"))
        conn.exec_driver_sql("INSERT INTO core.missing_matches VALUES (2, 27, 102, 101, 1, 2)")
    assert dbt(settings, "run", "--select", "mart_missing_matches") == 0
    assert rows(engine, "SELECT * FROM marts.mart_missing_matches") == [
        (2, 27, "Away FC", "Home FC", 1, 2)
    ]


def test_a_declared_match_that_was_loaded_is_an_error(full_season, engine, settings):
    """The number of missing matches is right, but it is not this one that is missing."""
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM core.missing_matches"))
        conn.execute(
            text(
                "UPDATE core.dim_competition_season SET expected_matches = 3 "
                "WHERE competition_id = 2 AND season_id = 27"
            )
        )
        conn.exec_driver_sql("INSERT INTO core.missing_matches VALUES (2, 27, 101, 102, 1, 1)")
    assert dbt(settings, "test", "--select", DECLARED) == 1


def test_a_new_seed_column_reaches_a_database_that_has_the_old_table(full_season, engine, settings):
    """dbt seed only truncates by default and then fails on the unknown column."""
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE core.expected_season_matches DROP COLUMN tiebreak"))
    assert dbt(settings, "seed", "--select", "expected_season_matches") == 0
