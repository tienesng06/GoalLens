"""Train, evaluate, activate, score and build the marts, in the throwaway database (M4).

Sixty made-up matches (tests/synthetic_shots.py) are added to the model input of the two fixture
matches. The last test transforms again, which removes them, and takes the model to the marts.
"""

import json
import pickle
from datetime import timedelta

import numpy as np
import pytest
from sqlalchemy import text

from goallens.db import repository
from goallens.load import LOCK_KEY, LoadLocked
from goallens.ml import ModelError, evaluate, registry, shot_features
from goallens.ml.dataset import (
    Split,
    development_shots,
    find_split,
    held_out_shots,
    training_penalties,
)
from goallens.ml.evaluate import run_evaluate
from goallens.ml.experiment import run_experiment
from goallens.ml.metrics import summary
from goallens.ml.report import evaluation_report
from goallens.ml.score import run_score
from goallens.ml.train import run_train
from goallens.transform import TransformError, run_marts, run_transform
from tests.integration.conftest import rows
from tests.integration.test_repository import insert_result, undo_results  # noqa: F401  (fixture)
from tests.synthetic_shots import make_shots

pytestmark = pytest.mark.integration

SCOPE = ["2:27"]


@pytest.fixture(scope="module")
def league(built, engine, settings, tmp_path_factory):
    """The made-up matches in features and core, and settings with their own MODEL_DIR."""
    shots = make_shots()
    model_columns = [c for c in shots.columns if c != "statsbomb_xg"]
    names = ", ".join(model_columns)
    values = ", ".join(f":{c}" for c in model_columns).replace(":shot_id", "CAST(:shot_id AS uuid)")
    with engine.begin() as conn:
        records = shots.to_dict("records")
        conn.execute(
            text(f"INSERT INTO features.shot_model_input ({names}) VALUES ({values})"), records
        )
        conn.execute(
            text("""
                INSERT INTO core.fact_shots
                    (shot_id, match_id, is_penalty, has_valid_location, statsbomb_xg)
                VALUES (CAST(:shot_id AS uuid), :match_id, false, true, :statsbomb_xg)
            """),
            records,
        )
    return settings.model_copy(update={"model_dir": tmp_path_factory.mktemp("models")})


@pytest.fixture(scope="module")
def trained(league, engine):
    return run_train(league, engine)


@pytest.fixture(scope="module")
def reports(tmp_path_factory):
    return tmp_path_factory.mktemp("reports")


@pytest.fixture(autouse=True)
def committed_code(monkeypatch):
    monkeypatch.setattr(evaluate, "code_commit", lambda: "c" * 40)


def entry_of(engine, version):
    with engine.connect() as conn:
        return registry.get(conn, version)


def set_column(engine, version, column, value):
    with engine.begin() as conn:
        conn.execute(
            text(f"UPDATE ml.model_registry SET {column} = :x WHERE model_version = :v"),
            {"x": json.dumps(value) if isinstance(value, (dict, list)) else value, "v": version},
        )


# Training


def test_training_registers_an_inactive_model_with_its_split(trained, league):
    assert not trained["is_active"]
    assert trained["feature_list"] == list(shot_features.FEATURES)
    # 62 matches: two fixture dates, then two a day from September 1. 70% = 43.4, 85% = 52.7.
    assert trained["split"]["train_end"] == "2015-09-21"
    assert trained["split"]["validation_end"] == "2015-09-26"
    assert {p: v["matches"] for p, v in trained["metrics"]["partitions"].items()} == {
        "train": 44,
        "validation": 10,
    }
    assert (trained["metrics"]["penalties"]["shots"], trained["penalty_xg"]) == (1, 1)
    assert "test" not in trained["metrics"]
    assert (league.model_dir / trained["artifact_path"]).exists()


def test_the_scaler_in_the_artifact_saw_only_the_training_rows(trained, league, engine):
    with engine.connect() as conn:
        training, _ = development_shots(conn, SCOPE, find_split(conn, SCOPE))
    scaler = registry.load_artifact(league.model_dir, trained)[0].named_transformers_["numeric"]
    distance = shot_features.distance_to_goal(training["x"], training["y"])
    assert scaler.mean_[0] == pytest.approx(distance.mean(), abs=1e-12)
    assert scaler.n_samples_seen_ == trained["metrics"]["partitions"]["train"]["shots"]


def test_partitions_read_from_the_database_share_no_match(trained, engine):
    with engine.connect() as conn:
        split = find_split(conn, SCOPE)
        parts = [*development_shots(conn, SCOPE, split), held_out_shots(conn, SCOPE, split)]
        total = conn.scalar(text("SELECT count(*) FROM features.shot_model_input"))
    a, b, c = (set(p["match_id"]) for p in parts)
    assert a and b and c and not (a & b or a & c or b & c)
    assert sum(map(len, parts)) == total
    assert max(parts[1]["match_date"]) <= split.validation_end < min(parts[2]["match_date"])


def test_penalties_after_the_training_period_are_not_counted(league, engine):
    """The fixtures have one penalty, scored."""
    [(day,)] = rows(
        engine,
        "SELECT match_date FROM core.fact_shots INNER JOIN core.dim_match USING (match_id) "
        "WHERE is_penalty",
    )
    with engine.connect() as conn:
        assert training_penalties(conn, SCOPE, Split(day, day + timedelta(9))) == (1, 1)
        with pytest.raises(ModelError, match="no penalty in the training period"):
            training_penalties(conn, SCOPE, Split(day - timedelta(1), day + timedelta(9)))


def test_training_and_experiments_do_not_depend_on_the_test_rows(trained, league, engine, reports):
    first = run_experiment(league, engine, reports)
    flip = text("UPDATE features.shot_model_input SET is_goal = NOT is_goal WHERE match_date > :d")
    with engine.begin() as conn:
        assert conn.execute(flip, {"d": trained["split"]["validation_end"]}).rowcount
    try:
        assert run_train(league, engine) == trained
        assert run_experiment(league, engine, reports) == first
    finally:
        with engine.begin() as conn:
            conn.execute(flip, {"d": trained["split"]["validation_end"]})
    written = (reports / "experiments.md").read_text()
    assert all(f"`{name}`" in written for name in shot_features.EXPERIMENTS)


def test_scope_decides_what_is_loaded_not_what_is_learned(trained, league, engine, reports):
    """With SCOPE alone the made-up season would be out of reach: no match to split."""
    other = league.model_copy(update={"scope": "11:27"})
    assert run_train(other, engine) == trained
    assert run_experiment(other, engine, reports) == run_experiment(league, engine, reports)
    with pytest.raises(ModelError, match="too few to split"):
        run_train(league.model_copy(update={"train_scope": "11:27"}), engine)


def test_training_again_changes_nothing_and_restores_a_lost_artifact(trained, league, engine):
    path = league.model_dir / trained["artifact_path"]
    before = path.read_bytes()
    assert run_train(league, engine) == trained
    path.unlink()
    assert run_train(league, engine) == trained
    assert path.read_bytes() == before
    assert rows(engine, "SELECT count(*) FROM ml.model_registry") == [(1,)]


def test_a_refit_with_other_bytes_must_agree_with_the_registered_metrics(
    trained, league, engine, caplog
):
    """What a CPU that rounds differently does: the same name, other bytes."""
    name, path = trained["model_version"], league.model_dir / trained["artifact_path"]
    metrics = entry_of(engine, name)["metrics"]
    path.unlink()
    set_column(engine, name, "artifact_sha256", "0" * 64)
    metrics["coefficients"]["shot_angle"] += 1e-3
    set_column(engine, name, "metrics", metrics)
    with pytest.raises(ModelError, match="differs from the registered one"):
        run_train(league, engine)
    assert not path.exists()

    metrics["coefficients"]["shot_angle"] -= 1e-3 - 1e-8
    set_column(engine, name, "metrics", metrics)
    assert run_train(league, engine)["artifact_sha256"] == trained["artifact_sha256"]
    assert "SHA-256 updated" in caplog.text
    set_column(engine, name, "metrics", trained["metrics"])


# Artifact


class Payload:
    """Runs code when unpickled."""

    def __init__(self, path):
        self.path = path

    def __reduce__(self):
        return open, (str(self.path), "w")


def test_a_changed_artifact_is_refused_before_it_is_opened(trained, league, tmp_path):
    path = league.model_dir / trained["artifact_path"]
    good = path.read_bytes()
    try:
        for bad in (good[:-1] + bytes([good[-1] ^ 1]), pickle.dumps(Payload(tmp_path / "ran"))):
            path.write_bytes(bad)
            with pytest.raises(ModelError, match="SHA-256 differs"):
                registry.load_artifact(league.model_dir, trained)
        assert not (tmp_path / "ran").exists()
    finally:
        path.write_bytes(good)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"feature_list": ["shot_angle"]}, "other features"),
        ({"package_versions": {"scikit-learn": "1.0"}}, "trained with scikit-learn 1.0"),
        ({"artifact_path": "gone.joblib"}, "run make train to restore it"),
    ],
)
def test_an_artifact_that_does_not_match_its_entry_is_refused(trained, league, change, message):
    with pytest.raises(ModelError, match=message):
        registry.load_artifact(league.model_dir, trained | change)


def test_a_model_is_not_given_features_made_by_other_code(trained, league, monkeypatch):
    monkeypatch.setattr(shot_features, "FEATURE_CODE_VERSION", 99)
    with pytest.raises(ModelError, match="feature code"):
        registry.load_artifact(league.model_dir, trained)


# Evaluation and activation


def test_a_model_must_be_known_and_evaluated_to_be_activated(trained, league, engine):
    with pytest.raises(ModelError, match="logreg-unknown is not in"):
        registry.activate(league, engine, "logreg-unknown")
    with pytest.raises(ModelError, match="has no test metrics"):
        registry.activate(league, engine, trained["model_version"])


@pytest.fixture(scope="module")
def evaluated(trained, league, engine, reports):
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(evaluate, "code_commit", lambda: "c" * 40)
        run_evaluate(league, engine, trained["model_version"], reports)
    return entry_of(engine, trained["model_version"])


def test_evaluation_is_stored_and_reported(evaluated, reports):
    test = evaluated["metrics"]["test"]
    assert test["partition"]["matches"] == len(test["match_ids"]) == 8
    assert [e["commit"] for e in test["evaluations"]] == ["c" * 40]
    assert test["evaluations"][0]["test_already_seen_by"] == []
    assert test["metrics"].keys() == {"baseline", "model", "statsbomb"}
    assert not evaluated["is_active"]
    written = (reports / "evaluation.md").read_text()
    for part in ("## Reliability", "## ROC", "## Error analysis", "cccccccccccc", "Baseline"):
        assert part in written
    assert written.count("\n| 19 |") + written.count("\n| 20 |") >= 10  # bins of ~192 / 10 shots


def test_evaluation_compares_with_the_training_rate_and_statsbombs_xg(evaluated):
    test = evaluated["metrics"]["test"]
    shots = make_shots()
    shots = shots[shots["match_id"].isin(test["match_ids"])]
    goal = shots["is_goal"].to_numpy()
    baseline = float(evaluated["baseline_xg"])
    assert abs(goal.mean() - baseline) > 0.01  # or the test set's own rate would pass too
    for name, xg in (
        ("baseline", np.full(len(shots), baseline)),
        ("statsbomb", shots["statsbomb_xg"].to_numpy()),
    ):
        found = {k: test["metrics"][name][k] for k in ("log_loss", "brier", "roc_auc", "mean_xg")}
        assert found == pytest.approx(summary(goal, xg)), name


def test_the_report_can_be_written_again_from_the_registry(evaluated, reports):
    assert evaluation_report(evaluated) == (reports / "evaluation.md").read_text()


def test_the_test_matches_are_not_opened_for_a_second_version(evaluated, league, engine, reports):
    """Also not when its cutoff is a day later, which leaves 6 of the 8 matches."""
    copy = text("""
        INSERT INTO ml.model_registry
        SELECT (r).* FROM (
            SELECT jsonb_populate_record(m, jsonb_build_object(
                'model_version', CAST(:new AS text),
                'metrics', m.metrics - 'test',
                'split', m.split || jsonb_build_object('validation_end', CAST(:end AS text))
            )) AS r
            FROM ml.model_registry AS m WHERE model_version = :old
        ) AS copied
    """)
    old = evaluated["model_version"]
    with engine.begin() as conn:
        for new, end in (("same", "2015-09-26"), ("later", "2015-09-27")):
            conn.execute(copy, {"new": new, "end": end, "old": old})
    before = (reports / "evaluation.md").read_text()
    for new in ("same", "later"):
        with pytest.raises(ModelError, match=f"already used to evaluate {old}"):
            run_evaluate(league, engine, new, reports)
        assert "test" not in entry_of(engine, new)["metrics"]
    assert (reports / "evaluation.md").read_text() == before

    test = run_evaluate(league, engine, "later", reports, reopen_test=True)
    assert len(test["match_ids"]) == 6
    assert test["evaluations"][0]["test_already_seen_by"] == [old]
    assert f"| {old} |" in (reports / "evaluation.md").read_text()
    with engine.begin() as conn:
        conn.execute(text("DELETE FROM ml.model_registry WHERE model_version = 'later'"))


def test_evaluating_the_same_version_again_gives_the_same_metrics(
    evaluated, league, engine, reports
):
    test = run_evaluate(league, engine, evaluated["model_version"], reports)
    assert len(test["evaluations"]) == 2
    first = evaluated["metrics"]["test"]
    assert {k: v for k, v in test.items() if k != "evaluations"} == {
        k: v for k, v in first.items() if k != "evaluations"
    }


def test_activation_leaves_exactly_one_active_model(evaluated, league, engine):
    active = "SELECT model_version FROM ml.model_registry WHERE is_active"
    before = repository.data_version(engine)
    with engine.begin() as conn:
        conn.execute(text("UPDATE ml.model_registry SET is_active = false"))
        other = "UPDATE ml.model_registry SET is_active = true WHERE model_version = 'same'"
        assert conn.execute(text(other)).rowcount == 1
    registry.activate(league, engine, evaluated["model_version"])
    assert rows(engine, active) == [(evaluated["model_version"],)]
    assert repository.data_version(engine) != before


@pytest.mark.parametrize(
    ("content", "message"), [(None, "not found"), (b"broken", "SHA-256 differs")]
)
def test_a_model_without_its_artifact_does_not_replace_the_active_one(
    evaluated, league, engine, content, message
):
    path = league.model_dir / evaluated["artifact_path"]
    good = path.read_bytes()
    with engine.begin() as conn:
        conn.execute(text("UPDATE ml.model_registry SET is_active = false"))
        conn.execute(
            text("UPDATE ml.model_registry SET is_active = true WHERE model_version = 'same'")
        )
    try:
        path.unlink() if content is None else path.write_bytes(content)
        with pytest.raises(ModelError, match=message):
            registry.activate(league, engine, evaluated["model_version"])
    finally:
        path.write_bytes(good)
    active = "SELECT model_version FROM ml.model_registry WHERE is_active"
    assert rows(engine, active) == [("same",)]


# Scoring


def predictions(engine):
    return rows(
        engine,
        "SELECT shot_id, model_version, predicted_xg, method, run_id, core_invocation_id "
        "FROM ml.shot_predictions ORDER BY 1, 2",
    )


def test_scoring_covers_every_shot_and_can_be_repeated(evaluated, league, engine):
    registry.activate(league, engine, evaluated["model_version"])
    result = run_score(league, engine)
    assert result == {
        "orphans_deleted": 0,
        "model_version": evaluated["model_version"],
        "scored": 60 * 24 + 4,
        "constants": 2,
    }
    first = predictions(engine)
    assert run_score(league, engine) == result
    assert predictions(engine) == first
    constants = rows(
        engine,
        "SELECT method, predicted_xg FROM ml.shot_predictions WHERE method <> 'model' ORDER BY 1",
    )
    assert constants == [
        ("baseline_rate", evaluated["baseline_xg"]),
        ("penalty_rate", evaluated["penalty_xg"]),
    ]
    # run_id and invocation are the core build's, which read the only load.
    core = "SELECT DISTINCT run_id, invocation_id FROM meta.dq_results WHERE step = 'core'"
    assert {p[4:] for p in first} == set(rows(engine, core))


def test_a_saved_model_reproduces_its_predictions(evaluated, league, engine):
    """The stored values are the reloaded artifact's, on the shots the database holds."""
    from goallens.ml.dataset import all_shots
    from goallens.ml.train import predict

    with engine.connect() as conn:
        shots = all_shots(conn)
    again = predict(registry.load_artifact(league.model_dir, evaluated), shots)
    stored = {str(p[0]): float(p[2]) for p in predictions(engine) if p[3] == "model"}
    assert [stored[s] for s in shots["shot_id"]] == pytest.approx(again.tolist(), abs=5.1e-7)


@pytest.mark.parametrize("step", ["missing", "failed"])
def test_scoring_needs_a_passed_transform(league, engine, undo_results, step):  # noqa: F811
    if step == "failed":
        with engine.begin() as conn:
            insert_result(conn)
        with pytest.raises(TransformError, match="run make transform again"):
            run_score(league, engine)
        return
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE meta.dq_results RENAME TO dq_results_away"))
        conn.execute(text("CREATE TABLE meta.dq_results (LIKE meta.dq_results_away)"))
    try:
        with pytest.raises(TransformError, match="run make transform first"):
            run_score(league, engine)
    finally:
        with engine.begin() as conn:
            conn.execute(text("DROP TABLE meta.dq_results"))
            conn.execute(text("ALTER TABLE meta.dq_results_away RENAME TO dq_results"))


def test_every_writing_command_refuses_to_run_during_another(league, engine, reports):
    commands = [
        lambda: run_score(league, engine),
        lambda: run_train(league, engine),
        lambda: run_experiment(league, engine, reports),
        lambda: run_evaluate(league, engine, "any", reports),
        lambda: registry.activate(league, engine, "any"),
    ]
    with engine.connect() as other:
        other.execute(text("SELECT pg_advisory_lock(:k)"), {"k": LOCK_KEY})
        for command in commands:
            with pytest.raises(LoadLocked):
                command()
        other.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": LOCK_KEY})


def test_the_model_reaches_the_marts_after_a_new_transform(evaluated, league, engine):
    """Runs last. The transform rebuilds core without the made-up shots, for both versions."""
    version = evaluated["model_version"]
    registry.activate(league, engine, version)
    run_score(league, engine)
    with engine.begin() as conn:
        conn.execute(
            text("""
                INSERT INTO ml.shot_predictions
                SELECT shot_id, 'same', predicted_xg, method, run_id, core_invocation_id
                FROM ml.shot_predictions
            """)
        )
    assert run_transform(league, engine) == 0
    with pytest.raises(TransformError, match="run make score first"):
        run_marts(league, engine)
    result = run_score(league, engine)
    assert result["orphans_deleted"] == 2 * 60 * 24
    assert (result["scored"], result["constants"]) == (4, 2)
    assert run_marts(league, engine) == 0
    assert rows(engine, "SELECT DISTINCT xg_source FROM marts.mart_match_shots") == [(version,)]

    with engine.begin() as conn:
        conn.execute(text("UPDATE ml.model_registry SET is_active = false"))
        conn.execute(text("UPDATE ml.shot_predictions SET shot_id = gen_random_uuid()"))
    assert run_score(league, engine) == {"orphans_deleted": 12, "model_version": None}
    assert run_marts(league, engine) == 0
    assert repository.xg_source(engine) == "statsbomb"
