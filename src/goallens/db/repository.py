"""Read queries of the dashboard (SPEC §12): marts.*, and meta.* for runs and test results.

Imports pandas, which only the "app" dependency group installs, so nothing in the pipeline may
import this module. Every read opens a connection and closes it at once: a transaction left open
would block dbt from swapping the tables it rebuilds.
"""

import pandas as pd
from sqlalchemy import Engine, text


def _read(engine: Engine, sql: str, **params: object) -> pd.DataFrame:
    with engine.connect() as conn:
        try:
            return pd.read_sql(text(sql), conn, params=params)
        except pd.errors.DatabaseError as error:
            raise error.__cause__ or error from None  # pandas wraps SQLAlchemy's own error


# Runs, build results and data quality


def data_version(engine: Engine) -> tuple:
    """The cache key. Changes after every build, failed ones included, every load, and every train,
    evaluate and activate."""
    sql = """
        SELECT (SELECT max(id) FROM meta.dq_results), run_id::text, status,
            (SELECT max(trained_at) FROM ml.model_registry),
            (SELECT sum(jsonb_array_length(metrics -> 'test' -> 'evaluations'))
                FROM ml.model_registry),
            (SELECT model_version FROM ml.model_registry WHERE is_active)
        FROM (SELECT 1) AS one
        LEFT JOIN (
            SELECT run_id, status FROM meta.pipeline_runs ORDER BY started_at DESC LIMIT 1
        ) AS run ON true
    """
    with engine.connect() as conn:
        return tuple(conn.execute(text(sql)).one())


def latest_build(engine: Engine) -> pd.DataFrame:
    """Every dq_results row of the latest build of each step, core and marts.

    One step's build must not hide the other's failure. When dbt wrote no results there is a single
    'invocation' row whose invocation_id is NULL, so the latest row is also matched by its own id.
    """
    return _read(
        engine,
        """
        SELECT d.step, d.resource_type, d.node_name, d.model, d.status, d.failures, d.message,
            d.executed_at
        FROM meta.dq_results AS d
        INNER JOIN (
            SELECT DISTINCT ON (step) id, invocation_id
            FROM meta.dq_results ORDER BY step, id DESC
        ) AS latest ON d.id = latest.id OR d.invocation_id = latest.invocation_id
        ORDER BY d.step, d.resource_type, d.node_name
        """,
    )


def marts_behind(engine: Engine) -> bool:
    """Core has been built, or tried, since the latest marts build."""
    sql = """
        SELECT coalesce(max(id) FILTER (WHERE step = 'core')
            > max(id) FILTER (WHERE step = 'marts'), false)
        FROM meta.dq_results
    """
    with engine.connect() as conn:
        return conn.scalar(text(sql))


def freshness(engine: Engine) -> pd.DataFrame:
    """One row if a load ever succeeded: when, and whether it is newer than the latest build."""
    return _read(
        engine,
        """
        SELECT s.finished_at AS loaded_at, coalesce(s.started_at > b.started_at, true) AS not_built
        FROM (
            SELECT started_at, finished_at FROM meta.pipeline_runs
            WHERE status = 'success' ORDER BY started_at DESC LIMIT 1
        ) AS s
        LEFT JOIN (
            SELECT r.started_at
            FROM meta.dq_results AS d
            INNER JOIN meta.pipeline_runs AS r USING (run_id)
            ORDER BY d.id DESC LIMIT 1
        ) AS b ON true
        """,
    )


def latest_runs(engine: Engine) -> pd.DataFrame:
    return _read(
        engine,
        """
        SELECT run_id::text, trigger, status, started_at, finished_at, commit_sha
        FROM meta.pipeline_runs ORDER BY started_at DESC LIMIT 10
        """,
    )


def rejected_by_reason(engine: Engine) -> pd.DataFrame:
    return _read(
        engine,
        """
        SELECT stage, reason_code, count(*) AS records, max(created_at) AS latest
        FROM meta.rejected_records GROUP BY stage, reason_code ORDER BY records DESC, reason_code
        """,
    )


def schema_drift(engine: Engine) -> pd.DataFrame:
    return _read(
        engine,
        """
        SELECT d.entity, d.key_path, d.change, count(*) AS files, max(r.started_at) AS latest
        FROM meta.schema_drift AS d
        INNER JOIN meta.pipeline_runs AS r USING (run_id)
        GROUP BY d.entity, d.key_path, d.change ORDER BY d.entity, d.key_path
        """,
    )


# Seasons


def coverage(engine: Engine) -> pd.DataFrame:
    """Every season, the full ones first: the first loaded one is what a page opens with."""
    return _read(
        engine,
        """
        SELECT competition_id, season_id, competition_name, season_name, coverage_class,
            matches_loaded, expected_matches, missing_matches, events, shots, shot_goals, own_goals,
            goals, goals_per_match, invalid_location_shots, invalid_location_events, shootout_shots
        FROM marts.mart_coverage
        ORDER BY coverage_class <> 'full', competition_name, season_name DESC
        """,
    )


def missing_matches(engine: Engine, competition_id: int, season_id: int) -> pd.DataFrame:
    """The matches of a full season that the source lacks, with their official score."""
    return _read(
        engine,
        """
        SELECT home_team_name AS home, away_team_name AS away, home_score, away_score
        FROM marts.mart_missing_matches
        WHERE competition_id = :competition_id AND season_id = :season_id
        ORDER BY home_team_name, away_team_name
        """,
        competition_id=competition_id,
        season_id=season_id,
    )


def xg_source(engine: Engine) -> str | None:
    """'statsbomb', or the model version from M4; None when there is no shot."""
    sql = "SELECT xg_source FROM marts.mart_match_shots LIMIT 1"
    with engine.connect() as conn:
        return conn.scalar(text(sql))


# Models


def models(engine: Engine) -> pd.DataFrame:
    """Every registered model, the active one first, then the newest."""
    return _read(
        engine,
        """
        SELECT model_version, is_active, trained_at, feature_list, training_scope, metrics
        FROM ml.model_registry ORDER BY is_active DESC, trained_at DESC
        """,
    )


def penalties(engine: Engine, scope: list[str]) -> pd.DataFrame:
    """One row: penalties of the seasons in a training scope ("2:27"), their goals and their xG."""
    return _read(
        engine,
        """
        SELECT count(*) AS shots, count(*) FILTER (WHERE is_goal) AS goals,
            coalesce(sum(xg), 0)::float8 AS xg
        FROM marts.mart_match_shots
        WHERE is_penalty AND competition_id || ':' || season_id = ANY(:scope)
        """,
        scope=scope,
    )


# Players are shown under their usual name.
_USUAL_NAME = "coalesce(player_nickname, player_name) AS player_name"


# Shots. Every shot list has the same columns, which the shot map and shot table expect.

_SHOTS = f"""
    SELECT match_id, match_date, team_id, team_name, opponent_team_id, opponent_name, player_id,
        {_USUAL_NAME}, period, minute, second, x, y, has_valid_location, shot_type, situation,
        is_goal, outcome_name, xg, statsbomb_xg
    FROM marts.mart_match_shots
    WHERE {{}} ORDER BY match_date, match_id, event_index
"""


def match_shots(engine: Engine, match_id: int) -> pd.DataFrame:
    return _read(engine, _SHOTS.format("match_id = :match_id"), match_id=match_id)


def player_shots(
    engine: Engine, competition_id: int, season_id: int, player_id: int, team_id: int
) -> pd.DataFrame:
    where = (
        "competition_id = :competition_id AND season_id = :season_id "
        "AND player_id = :player_id AND team_id = :team_id"
    )
    return _read(
        engine,
        _SHOTS.format(where),
        competition_id=competition_id,
        season_id=season_id,
        player_id=player_id,
        team_id=team_id,
    )


def club_shots(engine: Engine, competition_id: int, season_id: int, team_id: int) -> pd.DataFrame:
    """Shots of the club's matches, for and against (team_id tells which)."""
    where = (
        "competition_id = :competition_id AND season_id = :season_id "
        "AND :team_id IN (team_id, opponent_team_id)"
    )
    return _read(
        engine,
        _SHOTS.format(where),
        competition_id=competition_id,
        season_id=season_id,
        team_id=team_id,
    )


# Matches


def matches(engine: Engine, competition_id: int, season_id: int) -> pd.DataFrame:
    return _read(
        engine,
        """
        SELECT match_id, match_date, match_week, team_id AS home_id, team_name AS home,
            opponent_team_id AS away_id, opponent_name AS away,
            goals AS home_goals, goals_against AS away_goals
        FROM marts.mart_match_summary
        WHERE competition_id = :competition_id AND season_id = :season_id AND is_home
        ORDER BY match_date, kick_off, match_id
        """,
        competition_id=competition_id,
        season_id=season_id,
    )


def match_summary(engine: Engine, match_id: int) -> pd.DataFrame:
    """Two rows, the home team first."""
    return _read(
        engine,
        """
        SELECT team_id, team_name, is_home, goals, own_goals_for, own_goal_times_for, shots,
            shot_goals, xg, npxg, statsbomb_xg
        FROM marts.mart_match_summary WHERE match_id = :match_id ORDER BY is_home DESC
        """,
        match_id=match_id,
    )


# Players


def players(engine: Engine, competition_id: int, season_id: int) -> pd.DataFrame:
    """One row per player and team, with the season's figures; most minutes first."""
    return _read(
        engine,
        f"""
        SELECT player_id, {_USUAL_NAME}, player_name AS full_name, team_id, team_name,
            appearances, starts, minutes_played, shots, goals, np_goals, penalty_goals, xg, npxg,
            goals_minus_xg, np_goals_minus_npxg, xg_per_shot, shots_p90, goals_p90, np_goals_p90,
            xg_p90, npxg_p90, small_sample, teams_in_season
        FROM marts.mart_player_season
        WHERE competition_id = :competition_id AND season_id = :season_id
        ORDER BY minutes_played DESC, full_name
        """,
        competition_id=competition_id,
        season_id=season_id,
    )


# Clubs and leagues. The marts hold only what §3.5 allows; these queries add no rule.


def club_seasons(engine: Engine) -> pd.DataFrame:
    return _read(
        engine,
        """
        SELECT competition_id, season_id, competition_name, season_name, matches_loaded
        FROM marts.mart_coverage
        WHERE (competition_id, season_id) IN (
            SELECT competition_id, season_id FROM marts.mart_club_season
        ) ORDER BY coverage_class <> 'full', competition_name, season_name DESC
        """,
    )


def clubs(engine: Engine, competition_id: int, season_id: int) -> pd.DataFrame:
    return _read(
        engine,
        """
        SELECT * FROM marts.mart_club_season
        WHERE competition_id = :competition_id AND season_id = :season_id ORDER BY team_name
        """,
        competition_id=competition_id,
        season_id=season_id,
    )


def club_trend(engine: Engine, competition_id: int, season_id: int, team_id: int) -> pd.DataFrame:
    return _read(
        engine,
        """
        SELECT match_id, match_number, match_date, opponent_team_id, opponent_name, is_home,
            goals, goals_against, points, cumulative_points, xg_for, xg_against, xg_difference,
            rolling5_xg_difference
        FROM marts.mart_club_match_trend
        WHERE competition_id = :competition_id AND season_id = :season_id AND team_id = :team_id
        ORDER BY match_number
        """,
        competition_id=competition_id,
        season_id=season_id,
        team_id=team_id,
    )


def league_seasons(engine: Engine) -> pd.DataFrame:
    return _read(
        engine,
        "SELECT * FROM marts.mart_league_season ORDER BY competition_name, season_name DESC",
    )


def league_table(engine: Engine, competition_id: int, season_id: int) -> pd.DataFrame:
    """The table in order. last_5: the latest results, the oldest first."""
    return _read(
        engine,
        """
        SELECT l.*, c.goals_minus_xg, c.goals_against_minus_xga, f.last_5
        FROM marts.mart_league_table AS l
        INNER JOIN marts.mart_club_season AS c USING (competition_id, season_id, team_id)
        INNER JOIN (
            SELECT competition_id, season_id, team_id, string_agg(
                CASE points WHEN 3 THEN 'W' WHEN 1 THEN 'D' ELSE 'L' END, ' ' ORDER BY match_number
            ) AS last_5
            FROM (
                SELECT *, max(match_number) OVER (
                    PARTITION BY competition_id, season_id, team_id
                ) AS played
                FROM marts.mart_club_match_trend
            ) AS results
            WHERE match_number > played - 5
            GROUP BY competition_id, season_id, team_id
        ) AS f USING (competition_id, season_id, team_id)
        WHERE competition_id = :competition_id AND season_id = :season_id
        ORDER BY l.rank, l.team_name
        """,
        competition_id=competition_id,
        season_id=season_id,
    )
