"""The marts with a GoalLens model active, on the synthetic fixtures (M4).

The predictions are written by hand, so every expected sum is worked out by hand too. Version B is
inactive and has other values: they must never show.

  Match 1, Home: 1010 0.4. Away: 2010 0.1, 2013 penalty 0.75.
  Match 2, Home: 1007 0.09 (outside the pitch), 2016 0.05. Away: 2012 0.2.
"""

from decimal import Decimal as D

import pytest
from sqlalchemy import text

from goallens.db import repository
from goallens.transform import passed_core_build, run_marts
from tests.integration.conftest import dbt, latest_results, rows

pytestmark = pytest.mark.integration

M1, M2 = 9000001, 9000002
HOME, AWAY = 101, 102
A = {1010: "0.4", 2010: "0.1", 2013: "0.75", 1007: "0.09", 2012: "0.2", 2016: "0.05"}
METHODS = {2013: "penalty_rate", 1007: "baseline_rate"}


def register(conn, version, *, active=False, penalty="0.75", baseline="0.09"):
    conn.execute(
        text("""
            INSERT INTO ml.model_registry (model_version, model_type, artifact_path,
                artifact_sha256, feature_list, training_scope, split, metrics, package_versions,
                penalty_xg, baseline_xg, is_active)
            VALUES (:version, 'logistic_regression', :version || '.joblib', repeat('0', 64),
                '[]', '[]', '{}', '{}', '{}', :penalty, :baseline, :active)
        """),
        {"version": version, "active": active, "penalty": penalty, "baseline": baseline},
    )


def predict(conn, version, values):
    """Write predictions by player: every fixture shot has its own player."""
    core = passed_core_build(conn)
    conn.execute(
        text("""
            INSERT INTO ml.shot_predictions
                (shot_id, model_version, predicted_xg, method, run_id, core_invocation_id)
            SELECT shot_id, :version, :xg, :method, :run_id, :invocation_id
            FROM core.fact_shots WHERE player_id = :player
        """),
        [
            {
                "version": version,
                "player": player,
                "xg": xg,
                "method": METHODS.get(player, "model"),
                **core._asdict(),
            }
            for player, xg in values.items()
        ],
    )


@pytest.fixture(scope="module")
def modelled(built, engine, settings):
    with engine.begin() as conn:
        register(conn, "model-a", active=True)
        register(conn, "model-b", penalty="0.5", baseline="0.5")
        predict(conn, "model-a", A)
        predict(conn, "model-b", dict.fromkeys(A, "0.5"))
    assert run_marts(settings, engine) == 0


def test_marts_use_only_the_active_model(modelled, engine):
    found = rows(
        engine,
        "SELECT player_id, xg, xg_source, xg_method, statsbomb_xg "
        "FROM marts.mart_match_shots ORDER BY match_id, event_index",
    )
    assert found == [
        (1010, D("0.4"), "model-a", "model", D("0.45")),
        (2010, D("0.1"), "model-a", "model", D("0.07")),
        (2013, D("0.75"), "model-a", "penalty_rate", D("0.78")),
        (1007, D("0.09"), "model-a", "baseline_rate", D("0.02")),
        (2012, D("0.2"), "model-a", "model", D("0.31")),
        (2016, D("0.05"), "model-a", "model", D("0.05")),
    ]
    assert repository.xg_source(engine) == "model-a"


def test_match_totals_are_the_models(modelled, engine):
    found = rows(
        engine,
        "SELECT match_id, team_id, xg, npxg, xg_against, statsbomb_xg "
        "FROM marts.mart_match_summary ORDER BY 1, 2",
    )
    assert found == [
        (M1, HOME, D("0.4"), D("0.4"), D("0.85"), D("0.45")),
        (M1, AWAY, D("0.85"), D("0.1"), D("0.4"), D("0.85")),
        (M2, HOME, D("0.14"), D("0.14"), D("0.2"), D("0.07")),
        (M2, AWAY, D("0.2"), D("0.2"), D("0.14"), D("0.31")),
    ]


def test_season_totals_reconcile_with_the_predictions(modelled, full_season, engine):
    """full_season runs assert_season_totals_balance on these clubs, against ml.shot_predictions."""
    found = rows(
        engine,
        "SELECT team_id, xg_for, xg_against, goals_minus_xg FROM marts.mart_club_season ORDER BY 1",
    )
    assert found == [
        (HOME, D("0.54"), D("1.05"), D("1.46")),
        (AWAY, D("1.05"), D("0.54"), D("0.95")),
    ]


@pytest.mark.parametrize(
    ("change", "failed"),
    [
        ("DELETE FROM {p} WHERE predicted_xg = 0.2", "assert_every_shot_is_scored"),
        ("UPDATE {p} SET method = 'model' WHERE predicted_xg = 0.75", "assert_prediction_methods"),
        (
            "UPDATE {p} SET predicted_xg = 0.8 WHERE predicted_xg = 0.75",
            "assert_prediction_methods",
        ),
        (
            "UPDATE {p} SET shot_id = gen_random_uuid() WHERE model_version = 'model-b' "
            "AND method = 'penalty_rate'",
            "source_relationships_ml_shot_predictions_shot_id__shot_id__ref_fact_shots_",
        ),
    ],
)
def test_bad_predictions_stop_the_build_and_keep_the_old_marts(
    modelled, engine, settings, change, failed
):
    before = rows(engine, "SELECT shot_id, xg FROM marts.mart_match_shots ORDER BY 1")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE ml.kept AS SELECT * FROM ml.shot_predictions"))
        assert conn.execute(text(change.format(p="ml.shot_predictions"))).rowcount
    try:
        assert run_marts(settings, engine) != 0
        assert [n for n, _, s in latest_results(engine) if s in ("fail", "error")] == [failed]
        assert rows(engine, "SELECT shot_id, xg FROM marts.mart_match_shots ORDER BY 1") == before
    finally:
        with engine.begin() as conn:
            conn.execute(text("TRUNCATE ml.shot_predictions"))
            conn.execute(text("INSERT INTO ml.shot_predictions SELECT * FROM ml.kept"))
            conn.execute(text("DROP TABLE ml.kept"))


def test_the_season_total_test_compares_with_the_predictions(
    modelled, full_season, settings, engine
):
    """Marts built before a prediction changed: only a comparison outside the marts can tell."""
    change = text("UPDATE ml.shot_predictions SET predicted_xg = :to WHERE predicted_xg = :at")
    with engine.begin() as conn:
        conn.execute(change, {"to": "0.21", "at": "0.2"})
    try:
        for name in ("assert_season_totals_balance", "assert_player_season_reconciles"):
            assert dbt(settings, "test", "--select", name) == 1
    finally:
        with engine.begin() as conn:
            conn.execute(change, {"to": "0.2", "at": "0.21"})
