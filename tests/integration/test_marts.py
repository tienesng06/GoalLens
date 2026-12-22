"""Marts on the synthetic fixtures, against sums worked out by hand (M3).

Shots, with their xG (tests/fixtures/make_fixtures.py):
  Match 1, Home: 1010 goal 0.45. Own goal in Home's favour. Away: 2010 blocked 0.07 (from a free
  kick), 2013 penalty goal 0.78.
  Match 2, Home: 1007 goal 0.02 (corner, outside the pitch), 2016 off target 0.05 (throw-in).
  Away: 2012 goal 0.31.
"""

from decimal import Decimal as D
from fractions import Fraction

import pytest
from sqlalchemy import text

from tests.integration.conftest import dbt, rows

pytestmark = pytest.mark.integration

M1, M2 = 9000001, 9000002
HOME, AWAY = 101, 102


def test_match_summary_counts_own_goals_in_the_score_but_not_in_xg(built, engine):
    found = rows(
        engine,
        "SELECT match_id, team_id, goals, goals_against, points, own_goals_for, shots, shot_goals, "
        "np_goals, xg, npxg, statsbomb_xg, xg_against, set_piece_shots, set_piece_xg "
        "FROM marts.mart_match_summary ORDER BY 1, 2",
    )
    assert found == [
        (M1, HOME, 2, 1, 3, 1, 1, 1, 1, D("0.45"), D("0.45"), D("0.45"), D("0.85"), 0, 0),
        (M1, AWAY, 1, 2, 0, 0, 2, 1, 0, D("0.85"), D("0.07"), D("0.85"), D("0.45"), 1, D("0.07")),
        (M2, HOME, 1, 1, 1, 0, 2, 1, 1, D("0.07"), D("0.07"), D("0.07"), D("0.31"), 1, D("0.02")),
        (M2, AWAY, 1, 1, 1, 0, 1, 1, 1, D("0.31"), D("0.31"), D("0.31"), D("0.07"), 0, 0),
    ]


def test_match_summary_against_columns_are_the_opponents(built, engine):
    """The own goal favours Home in match 1; the set-piece goal is Home's in match 2."""
    found = rows(
        engine,
        "SELECT match_id, team_id, own_goals_for, own_goals_against, set_piece_shots_against, "
        "set_piece_goals_against, set_piece_xg_against "
        "FROM marts.mart_match_summary ORDER BY 1, 2",
    )
    assert found == [
        (M1, HOME, 1, 0, 1, 0, D("0.07")),
        (M1, AWAY, 0, 1, 0, 0, 0),
        (M2, HOME, 0, 0, 0, 0, 0),
        (M2, AWAY, 0, 0, 1, 1, D("0.02")),
    ]


def test_match_shots_situation_and_opponent(built, engine):
    found = rows(
        engine,
        "SELECT player_id, situation, opponent_name, is_home, has_valid_location, xg_source "
        "FROM marts.mart_match_shots ORDER BY match_id, event_index",
    )
    assert found == [
        (1010, "open_play", "Away FC", True, True, "statsbomb"),
        (2010, "set_piece", "Home FC", False, True, "statsbomb"),
        (2013, "penalty", "Home FC", False, True, "statsbomb"),
        (1007, "set_piece", "Away FC", True, False, "statsbomb"),
        (2012, "open_play", "Home FC", False, True, "statsbomb"),
        (2016, "open_play", "Away FC", True, True, "statsbomb"),
    ]


def test_coverage_has_every_season_with_its_counts(built, engine):
    found = rows(
        engine,
        "SELECT competition_id, coverage_class, matches_loaded, missing_matches, shots, "
        "shot_goals, own_goals, goals, goals_per_match, invalid_location_shots, "
        "invalid_location_events, shootout_shots FROM marts.mart_coverage ORDER BY 1",
    )
    assert found == [
        (2, "sparse", 2, 378, 6, 4, 1, 5, D("2.5"), 1, 2, 2),
        (11, "not_loaded", 0, 380, 0, 0, 0, 0, None, 0, 0, 0),
    ]


def test_per_90_uses_exact_seconds(built, engine):
    """1007 plays both matches, 5730 + 5500 s; the rounded minutes would give 0.480846."""
    ((seconds, shots, shots_p90, xg_p90, small_sample),) = rows(
        engine,
        "SELECT seconds_played, shots, shots_p90, xg_p90, small_sample "
        "FROM marts.mart_player_season WHERE player_id = 1007",
    )
    assert (seconds, shots, small_sample) == (11230, 1, True)
    assert abs(Fraction(shots_p90) - Fraction(5400, 11230)) < Fraction(1, 10**9)
    assert abs(Fraction(xg_p90) - Fraction(2, 100) * Fraction(5400, 11230)) < Fraction(1, 10**9)


def test_a_player_of_two_teams_has_a_row_and_shots_per_team(built, engine):
    found = rows(
        engine,
        "SELECT team_id, seconds_played, shots, xg, teams_in_season "
        "FROM marts.mart_player_season WHERE player_id = 2016 ORDER BY team_id",
    )
    assert found == [(HOME, 2130, 1, D("0.05"), 2), (AWAY, 780, 0, 0, 2)]


def test_player_season_starts_and_penalty_goals(built, engine):
    """1007 starts twice; 2016 comes on twice; 2013 scores the penalty, 2012 from open play."""
    found = rows(
        engine,
        "SELECT player_id, team_id, appearances, starts, goals, np_goals, penalty_goals "
        "FROM marts.mart_player_season WHERE player_id IN (1007, 2012, 2013, 2016) ORDER BY 1, 2",
    )
    assert [row for row in found if row[0] == 2016] == [
        (2016, HOME, 1, 0, 0, 0, 0),
        (2016, AWAY, 1, 0, 0, 0, 0),
    ]
    assert {(row[0], *row[3:]) for row in found if row[0] != 2016} == {
        (1007, 2, 1, 1, 0),
        (2012, 0, 1, 1, 0),
        (2013, 0, 1, 0, 1),
    }


def test_unused_substitutes_have_no_player_season(built, engine):
    assert rows(
        engine, "SELECT count(*), min(seconds_played) > 0 FROM marts.mart_player_season"
    ) == [(30, True)]  # 15 per team


def test_a_sparse_season_has_no_club_or_league_rows(built, engine):
    for mart in ("club_season", "club_match_trend", "league_table", "league_season"):
        assert rows(engine, f"SELECT count(*) FROM marts.mart_{mart}") == [(0,)]


# From here on the fixture season is full: two teams, two matches.


def test_league_table_of_a_full_season(full_season, engine):
    found = rows(
        engine,
        "SELECT rank, team_id, played, won, drawn, lost, goals_for, goals_against, points, "
        "xg_for, xg_against, rank_xg_difference, rank_gap "
        "FROM marts.mart_league_table ORDER BY rank",
    )
    assert found == [
        (1, HOME, 2, 1, 1, 0, 3, 2, 4, D("0.52"), D("1.16"), 2, 1),
        (2, AWAY, 2, 0, 1, 1, 2, 3, 1, D("1.16"), D("0.52"), 1, -1),
    ]


def test_club_season_compares_xg_with_goals_from_shots_only(full_season, engine):
    found = rows(
        engine,
        "SELECT team_id, goals_for, own_goals_for, goals_minus_xg, goals_against_minus_xga, "
        "npxg_for, set_piece_goals_for, set_piece_xg_for, home_matches, away_points "
        "FROM marts.mart_club_season ORDER BY team_id",
    )
    assert found == [
        (HOME, 3, 1, D("1.48"), D("0.84"), D("0.52"), 1, D("0.02"), 2, 0),
        (AWAY, 2, 0, D("0.84"), D("1.48"), D("0.38"), 0, D("0.07"), 0, 1),
    ]


def test_club_season_splits_xg_by_venue(full_season, engine):
    """Home FC plays both matches at home."""
    found = rows(
        engine,
        "SELECT team_id, home_xg_for, home_xg_against, away_xg_for, away_xg_against "
        "FROM marts.mart_club_season ORDER BY team_id",
    )
    assert found == [
        (HOME, D("0.52"), D("1.16"), 0, 0),
        (AWAY, 0, 0, D("1.16"), D("0.52")),
    ]


def test_club_trend_accumulates_points_in_date_order(full_season, engine):
    found = rows(
        engine,
        "SELECT match_number, match_id, cumulative_points, xg_difference, rolling5_xg_difference "
        "FROM marts.mart_club_match_trend WHERE team_id = 101 ORDER BY 1",
    )
    assert found == [(1, M1, 3, D("-0.40"), None), (2, M2, 4, D("-0.24"), None)]


def test_league_season_averages(full_season, engine):
    found = rows(
        engine,
        "SELECT matches, goals_per_match, shots_per_match, xg_per_match, "
        "round(conversion_rate, 6), home_win_rate, draw_rate, away_win_rate, home_advantage, "
        "points_spread, points_stddev FROM marts.mart_league_season",
    )
    # home_advantage: Home's 4 points from 2 matches - Away's 1 point from 2.
    assert found == [
        (2, D("2.5"), 3, D("0.84"), D("0.666667"), D("0.5"), D("0.5"), 0, D("1.5"), 3, D("1.5"))
    ]


def test_official_table_test_catches_a_wrong_table(full_season, settings):
    assert dbt(settings, "test", "--select", "assert_league_table_matches_official") == 1


def test_a_full_season_without_a_tiebreak_rule_is_an_error(full_season, engine, settings):
    check = ("test", "--select", "assert_full_seasons_have_tiebreak")
    change = text(
        "UPDATE core.expected_season_matches SET tiebreak = :rule "
        "WHERE competition_id = 2 AND season_id = 27"
    )
    assert dbt(settings, *check) == 0
    with engine.begin() as conn:
        conn.execute(change, {"rule": None})
    try:
        assert dbt(settings, *check) == 1
    finally:
        with engine.begin() as conn:
            conn.execute(change, {"rule": "goal_difference"})
