"""Read the model input and split it by date (SPEC §10.5).

Training and experiments read development_shots, whose SQL stops at the validation cutoff, so they
never hold a test row. Only evaluate.py calls held_out_shots.
"""

from collections.abc import Iterable
from datetime import date
from typing import NamedTuple

import pandas as pd
from sqlalchemy import Connection, text

from goallens.config import CompetitionSeason
from goallens.ml import ModelError

TRAIN_PERCENT, VALIDATION_PERCENT = 70, 85  # cumulative shares of the matches


class Split(NamedTuple):
    """Last match dates of the training and validation partitions; the test set is what follows."""

    train_end: date
    validation_end: date


MATCHES_PER_DATE = text("""
    SELECT match_date, count(DISTINCT match_id) FROM features.shot_model_input
    WHERE concat(competition_id, ':', season_id) = ANY(:scope)
    GROUP BY match_date ORDER BY match_date
""")

SHOTS = """
    SELECT shot_id::text, match_id, match_date, x::float8, y::float8, body_part, shot_type,
        play_pattern, under_pressure, first_time, one_on_one, technique, assist_type,
        score_diff_before_shot, is_goal
    FROM features.shot_model_input
    WHERE {} ORDER BY shot_id
"""
IN_SCOPE = "concat(competition_id, ':', season_id) = ANY(:scope)"

PENALTIES = text("""
    SELECT count(*) AS shots, count(*) FILTER (WHERE s.is_goal) AS goals
    FROM core.fact_shots AS s INNER JOIN core.dim_match AS m USING (match_id)
    WHERE s.is_penalty AND m.match_date <= :train_end
        AND concat(m.competition_id, ':', m.season_id) = ANY(:scope)
""")


def scope_keys(scope: Iterable[CompetitionSeason]) -> list[str]:
    return [f"{competition}:{season}" for competition, season in scope]


def split_by_date(matches_per_date: Iterable[tuple[date, int]]) -> Split:
    """Cut after the first dates that complete 70% and 85% of the matches; no date is divided."""
    dates = sorted(matches_per_date)
    total = sum(n for _, n in dates)
    ends, seen = [], 0
    for day, n in dates:
        seen += n
        if len(ends) < 2 and 100 * seen >= (TRAIN_PERCENT, VALIDATION_PERCENT)[len(ends)] * total:
            ends.append(day)
    if len(ends) < 2 or ends[1] == dates[-1][0]:
        raise ModelError(
            f"{total} matches on {len(dates)} dates are too few to split into training, validation "
            "and test"
        )
    return Split(*ends)


def _shots(conn: Connection, where: str, **params: object) -> pd.DataFrame:
    return pd.read_sql(text(SHOTS.format(where)), conn, params=params)


def find_split(conn: Connection, scope: list[str]) -> Split:
    return split_by_date([tuple(r) for r in conn.execute(MATCHES_PER_DATE, {"scope": scope})])


def development_shots(
    conn: Connection, scope: list[str], split: Split
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The training and validation shots."""
    where = f"{IN_SCOPE} AND match_date <= :until"
    shots = _shots(conn, where, scope=scope, until=split.validation_end)
    in_train = shots["match_date"] <= split.train_end
    return shots[in_train].reset_index(drop=True), shots[~in_train].reset_index(drop=True)


def held_out_match_ids(conn: Connection, scope: list[str], split: Split) -> list[int]:
    where = f"{IN_SCOPE} AND match_date > :after"
    sql = f"SELECT DISTINCT match_id FROM features.shot_model_input WHERE {where} ORDER BY match_id"
    return list(conn.scalars(text(sql), {"scope": scope, "after": split.validation_end}))


def held_out_shots(conn: Connection, scope: list[str], split: Split) -> pd.DataFrame:
    """The held-out shots with StatsBomb's xG as the benchmark. Only for the final evaluation."""
    where = f"{IN_SCOPE} AND match_date > :after"
    shots = _shots(conn, where, scope=scope, after=split.validation_end)
    benchmark = pd.read_sql(
        text(
            "SELECT shot_id::text, statsbomb_xg::float8 FROM core.fact_shots "
            "WHERE match_id = ANY(:ids)"
        ),
        conn,
        params={"ids": shots["match_id"].unique().tolist()},
    )
    return shots.merge(benchmark, on="shot_id", how="left", validate="one_to_one")


def all_shots(conn: Connection) -> pd.DataFrame:
    """Every shot the model can score, in any season."""
    return _shots(conn, "true")


def training_penalties(conn: Connection, scope: list[str], split: Split) -> tuple[int, int]:
    """(taken, scored) in the training period."""
    params = {"scope": scope, "train_end": split.train_end}
    taken, scored = conn.execute(PENALTIES, params).one()
    if not taken:
        raise ModelError("no penalty in the training period, so penalties would have no xG")
    return taken, scored
