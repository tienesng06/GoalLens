"""Split, fit, version, experiments and metrics on made-up shots; no database."""

import subprocess
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from goallens.ml import ModelError, metrics, shot_features, train
from goallens.ml.dataset import Split, split_by_date
from goallens.ml.evaluate import code_commit, measure
from goallens.ml.experiment import lower_bound, try_features
from goallens.ml.report import verdict

BASE = shot_features.BASE_FEATURES


def day(n):
    return date(2015, 8, 1) + timedelta(days=n)


@pytest.fixture(scope="module")
def shots():
    from tests.synthetic_shots import make_shots

    return make_shots()


@pytest.fixture(scope="module")
def parts(shots):
    split = split_by_date(shots.groupby("match_date")["match_id"].nunique().items())
    dates = shots["match_date"]
    return (
        shots[dates <= split.train_end],
        shots[(dates > split.train_end) & (dates <= split.validation_end)],
        shots[dates > split.validation_end],
    )


# Split


def test_split_cuts_after_the_dates_that_reach_70_and_85_percent():
    """20 matches: day 3 reaches exactly 14 (70%), day 5 passes 17 (85%) and stays whole."""
    counts = [(day(i), n) for i, n in enumerate([6, 5, 3, 2, 3, 1], start=1)]
    assert split_by_date(counts) == Split(day(3), day(5))
    assert split_by_date(reversed(counts)) == Split(day(3), day(5))


@pytest.mark.parametrize("counts", [[], [(day(1), 9)], [(day(1), 7), (day(2), 9)]])
def test_split_refuses_too_few_dates(counts):
    with pytest.raises(ModelError, match="too few to split"):
        split_by_date(counts)


def test_partitions_share_no_match_and_no_date(parts, shots):
    for column in ("match_id", "match_date"):
        a, b, c = (set(part[column]) for part in parts)
        assert not (a & b or a & c or b & c)
    assert [part["match_id"].nunique() for part in parts] == [42, 10, 8]
    assert sum(map(len, parts)) == len(shots)


# Fit


def test_preprocessing_learns_from_the_training_shots_only(parts):
    """The other partition is far out and has a play pattern of its own: neither leaves a mark."""
    training, validation, _ = parts
    validation = validation.assign(x=1.0, play_pattern="Only Later")
    pipeline = train.fit(training, BASE)
    before = train.predict(pipeline, training)
    scaler = pipeline[0].named_transformers_["numeric"]
    distance = shot_features.distance_to_goal(training["x"], training["y"])
    assert scaler.mean_[0] == pytest.approx(distance.mean())
    assert scaler.n_samples_seen_ == len(training)
    encoder = pipeline[0].named_transformers_["categories"]
    assert "Only Later" not in np.concatenate(encoder.categories_)
    assert np.isfinite(train.predict(pipeline, validation)).all()
    assert (train.predict(pipeline, training) == before).all()


def test_columns_outside_the_allowlist_change_nothing(parts):
    training, _, _ = parts
    changed = training.assign(statsbomb_xg=0.5, match_id=1, outcome_name="Goal", end_x=120.0)
    same = train.predict(train.fit(training, BASE), training)
    assert (train.predict(train.fit(changed, BASE), changed) == same).all()


def test_total_xg_on_the_training_set_equals_its_goals(parts):
    """True at the optimum of a model with an intercept; a solver stopped early misses it."""
    training, _, _ = parts
    total = train.predict(train.fit(training, BASE), training).sum()
    assert total == pytest.approx(training["is_goal"].sum(), abs=1e-4)


def test_a_fit_that_does_not_converge_is_an_error(parts, monkeypatch):
    monkeypatch.setitem(train.PARAMS, "max_iter", 1)
    with pytest.raises(ModelError, match="could not be fitted cleanly"):
        train.fit(parts[0], BASE)


def test_predictions_are_probabilities_and_follow_distance(parts):
    training, _, test = parts
    pipeline = train.fit(training, BASE)
    p = train.predict(pipeline, test)
    assert np.isfinite(p).all() and (p > 0).all() and (p < 1).all()
    near, far = (test.iloc[[0]].assign(x=x, y=40.0) for x in (114.0, 90.0))
    assert train.predict(pipeline, near)[0] > train.predict(pipeline, far)[0]


# Version


def test_version_depends_on_every_input_and_on_nothing_else(shots, monkeypatch):
    split = Split(day(1), day(2))

    def name(data=shots, penalties=(9, 7), features=BASE, split=split, scope=("2:27",), seed=1):
        return train.model_version(data, penalties, features, split, list(scope), seed)

    first = name()
    assert first.startswith("logreg-") and len(first) == len("logreg-") + 12
    assert name(shots.sample(frac=1, random_state=3)) == first
    assert name(shots.assign(statsbomb_xg=0.1, technique="Lob")) == first  # not used by BASE
    others = [
        name(shots.assign(x=shots["x"] - 0.1)),
        name(shots.assign(is_goal=~shots["is_goal"])),
        name(penalties=(9, 8)),
        name(features=(*BASE, "technique")),
        name(split=Split(day(1), day(3))),
        name(scope=("2:27", "11:27")),
        name(seed=2),
    ]
    monkeypatch.setattr(shot_features, "FEATURE_CODE_VERSION", 2)
    others.append(name())
    monkeypatch.setitem(train.PARAMS, "alpha", 2.0)
    others.append(name())
    assert len({first, *others}) == len(others) + 1


def test_version_does_not_depend_on_computed_geometry(shots, monkeypatch):
    """The last bit of hypot and atan2 differs between CPUs."""
    split = Split(day(1), day(2))
    first = train.model_version(shots, (9, 7), BASE, split, ["2:27"], 1)
    monkeypatch.setattr(shot_features, "distance_to_goal", lambda x, y: x * 0)
    assert train.model_version(shots, (9, 7), BASE, split, ["2:27"], 1) == first


# Experiments


def test_a_small_noisy_gain_is_not_kept_but_a_steady_one_is():
    random = np.random.default_rng(0)
    matches = np.repeat(np.arange(50), 20)
    old = random.uniform(0.1, 0.5, 1000)
    noisy = old - 0.0005 + random.normal(0, 0.05, 1000)
    noisy += old.mean() - 0.0005 - noisy.mean()  # exactly 0.0005 better on average
    assert (old - noisy).mean() == pytest.approx(0.0005)
    assert lower_bound(old, noisy, matches, 1) < 0
    assert lower_bound(old, old - 0.0005, matches, 1) == pytest.approx(0.0005)


def test_experiments_keep_a_feature_that_matters_and_build_on_it(parts):
    """technique decides these goals; the others are random."""
    random = np.random.default_rng(5)

    def with_signal(shots):
        volley = shots["technique"] == "Volley"
        return shots.assign(is_goal=random.random(len(shots)) < np.where(volley, 0.5, 0.05))

    rows = try_features(with_signal(parts[0]), with_signal(parts[1]), seed=1)
    assert [r["feature"] for r in rows] == [None, *shot_features.EXPERIMENTS]
    assert {r["feature"]: r["kept"] for r in rows[1:]}["technique"]
    after = {r["feature"]: r for r in rows}
    # The next feature is compared with the set that now has technique, not with the base set.
    expected = after["technique"]["log_loss"] - after["assist_type"]["log_loss"]
    assert after["assist_type"]["reduction"] == pytest.approx(expected)


# Metrics


def test_metrics_by_hand():
    goal, p = np.array([True, False, False, True]), np.array([0.8, 0.5, 0.2, 0.4])
    found = metrics.summary(goal, p)
    assert found["log_loss"] == pytest.approx(-np.log([0.8, 0.5, 0.8, 0.4]).mean())
    assert found["brier"] == pytest.approx((0.04 + 0.25 + 0.04 + 0.36) / 4)
    assert found["roc_auc"] == 0.75  # 3 of the 4 goal/miss pairs are in the right order
    assert found["mean_xg"] == pytest.approx(0.475)


def test_wilson_interval_of_the_training_penalties():
    assert metrics.wilson(55, 63) == pytest.approx((0.7689, 0.9342), abs=1e-4)
    assert metrics.wilson(0, 10)[0] == 0


def test_reliability_bins_hold_every_shot_once():
    p = np.linspace(0.01, 0.99, 103)
    goal = np.arange(103) % 3 == 0
    bins = metrics.reliability(goal, p)
    assert len(bins) == 10 and {b["shots"] for b in bins} == {10, 11}
    assert sum(b["goals"] for b in bins) == goal.sum()
    assert [b["predicted"] for b in bins] == sorted(b["predicted"] for b in bins)
    assert bins[0]["predicted"] == pytest.approx(p[:11].mean())
    (constant,) = metrics.reliability(goal, np.full(103, 0.3))
    assert (constant["shots"], constant["goals"]) == (103, goal.sum())


def test_bootstrap_draws_matches_not_shots():
    """Ten matches whose shots all agree: only ten values are independent. Drawing single shots
    would give a standard error ten times smaller."""
    matches = np.repeat(np.arange(10), 100)
    values = (matches < 5).astype(float)[:, None]
    samples = metrics.bootstrap_means(values, matches, seed=1)
    assert samples.shape == (metrics.RESAMPLES, 1)
    assert samples.mean() == pytest.approx(0.5, abs=0.02)
    assert samples.std() == pytest.approx(0.5 / np.sqrt(10), rel=0.05)
    assert (samples == metrics.bootstrap_means(values, matches, seed=1)).all()


def test_bootstrap_divides_by_the_shots_of_the_drawn_matches():
    """Matches of 1, 10 and 50 shots, every value 1: the mean is 1 whichever matches are drawn."""
    matches = np.repeat([0, 1, 2], [1, 10, 50])
    assert (metrics.bootstrap_means(np.ones((61, 1)), matches, seed=1) == 1).all()


def test_bootstrap_weighs_a_match_by_its_shots():
    """Ten matches of 10 shots worth 1 and ten of 90 worth 0: 0.1 per shot, but 0.5 per match."""
    matches = np.repeat(np.arange(20), [10] * 10 + [90] * 10)
    values = (matches < 10).astype(float)[:, None]
    assert metrics.bootstrap_means(values, matches, seed=1).mean() == pytest.approx(0.1, abs=0.05)


def test_interval_leaves_out_two_and_a_half_percent_on_each_side():
    assert metrics.interval(np.arange(1001)) == [25, 975]


def test_error_groups_put_edges_in_the_upper_band():
    shots = pd.DataFrame(
        {
            "is_goal": [True, False, False],
            "body_part": ["foot", "foot", "head"],
            "shot_type": "open_play",
            "statsbomb_xg": 0.1,
        }
    )
    distance, angle = np.array([5.9, 6.0, 40.0]), np.array([0.0, 0.2, np.pi])
    rows = metrics.error_groups(shots, np.array([0.5, 0.2, 0.1]), distance, angle)
    found = {(r["dimension"], r["group"]): r for r in rows}
    assert [k[1] for k in found if k[0] == "distance"] == ["0 to 6", "6 to 12", "24+"]
    assert found["body_part", "foot"]["shots"] == 2 and found["body_part", "foot"]["goals"] == 1
    assert found["body_part", "foot"]["xg"] == pytest.approx(0.7)
    for dimension in ("distance", "angle", "body_part", "shot_type"):
        assert sum(r["shots"] for r in rows if r["dimension"] == dimension) == 3
    assert all(r["small"] for r in rows)


# Evaluation


def test_measure_compares_three_predictions_on_the_same_shots(parts):
    training, _, test = parts
    model = train.predict(train.fit(training, BASE), test)
    found = measure(test, model, training["is_goal"].mean(), seed=1)
    assert found["partition"]["shots"] == len(test)
    assert found["metrics"].keys() == {"baseline", "model", "statsbomb"}
    assert found["metrics"]["baseline"]["roc_auc"] == 0.5
    assert len(found["reliability"]["baseline"]) == 1
    assert found["metrics"]["model"]["log_loss"] < found["metrics"]["baseline"]["log_loss"]
    for name, m in found["metrics"].items():
        low, high = m["log_loss_interval"]
        assert low < m["log_loss"] < high, name
    against = found["model_minus"]["baseline"]["log_loss"]
    assert against["interval"][0] < against["difference"] < against["interval"][1]


def test_verdict_claims_nothing_when_the_interval_holds_zero():
    assert verdict({"interval": [-0.02, -0.01]}) == "better"
    assert verdict({"interval": [-0.01, 0.002]}) == "no difference shown"
    assert verdict({"interval": [0.001, 0.01]}) == "worse"


def test_evaluation_needs_committed_code(tmp_path):
    def git(*args):
        identity = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
        subprocess.run(["git", *identity, *args], cwd=tmp_path, check=True, capture_output=True)

    with pytest.raises(ModelError, match="git is needed"):
        code_commit(tmp_path)
    git("init")
    for folder in ("src", "dbt", "docs"):
        (tmp_path / folder).mkdir()
        (tmp_path / folder / "a").write_text("1")
    git("add", ".")
    git("commit", "-m", "x")
    commit = code_commit(tmp_path)
    assert len(commit) == 40
    (tmp_path / "docs" / "a").write_text("2")
    assert code_commit(tmp_path) == commit
    for changed in ("src/a", "dbt/new"):
        (tmp_path / changed).write_text("2")
        with pytest.raises(ModelError, match="commit the changes"):
            code_commit(tmp_path)
        git("checkout", "--", "src")
