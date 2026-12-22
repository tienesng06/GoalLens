"""Train the logistic regression on the training partition and register it, inactive (SPEC §10).

The test partition is not read here: goallens model evaluate opens it.
"""

import hashlib
import io
import json
import logging
import warnings
from importlib.metadata import version

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sqlalchemy import Engine

from goallens.config import Settings
from goallens.load import pipeline_lock
from goallens.ml import ModelError, registry, shot_features
from goallens.ml.dataset import (
    TRAIN_PERCENT,
    VALIDATION_PERCENT,
    Split,
    development_shots,
    find_split,
    scope_keys,
    training_penalties,
)
from goallens.ml.metrics import summary, wilson
from goallens.ml.shot_features import FLAGS, NUMERIC, SOURCES, build_features
from goallens.transform import passed_core_build

logger = logging.getLogger(__name__)

# Fixed before any experiment. newton-cholesky with a small tol reaches the optimum almost exactly,
# so that total xG equals total goals on the training set and other machines get the same model.
PARAMS = {"alpha": 1.0, "solver": "newton-cholesky", "tol": 1e-8, "max_iter": 10_000}
PACKAGES = ("scikit-learn", "numpy", "scipy", "joblib")


def make_pipeline(features: tuple[str, ...]) -> Pipeline:
    numeric = [f for f in features if f in NUMERIC]
    flags = [f for f in features if f in FLAGS]
    categories = [f for f in features if f not in NUMERIC and f not in FLAGS]
    encoder = OneHotEncoder(handle_unknown="ignore", sparse_output=False)
    preprocess = ColumnTransformer(
        [
            ("numeric", StandardScaler(), numeric),
            ("flags", "passthrough", flags),
            ("categories", encoder, categories),
        ],
        verbose_feature_names_out=False,
    )
    return Pipeline([("preprocess", preprocess), ("model", LogisticRegression(**PARAMS))])


def fit(train: pd.DataFrame, features: tuple[str, ...]) -> Pipeline:
    """Fit preprocessing and model on these shots only. A solver that stops early is an error."""
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        try:
            return make_pipeline(features).fit(build_features(train, features), train["is_goal"])
        except Warning as warning:
            raise ModelError(f"the model could not be fitted cleanly: {warning}") from warning


def predict(pipeline: Pipeline, shots: pd.DataFrame) -> np.ndarray:
    features = tuple(pipeline.feature_names_in_)
    return pipeline.predict_proba(build_features(shots, features))[:, 1]


def package_versions() -> dict[str, str]:
    return {name: version(name) for name in PACKAGES}


def model_version(
    development: pd.DataFrame,
    penalties: tuple[int, int],
    features: tuple[str, ...],
    split: Split,
    scope: list[str],
    seed: int,
) -> str:
    """A name made from everything that decides the model: same inputs, same name.

    It hashes raw inputs and FEATURE_CODE_VERSION, never computed distances or angles: their last
    bit differs between CPUs, and the name must not.
    """
    raw = dict.fromkeys(column for f in features for column in SOURCES[f])
    columns = ["shot_id", "match_id", "match_date", *raw, "is_goal"]
    identity = {
        "shots": development.sort_values("shot_id")[columns].to_dict("split")["data"],
        "penalties": penalties,
        "features": features,
        "feature_code": shot_features.FEATURE_CODE_VERSION,
        "params": PARAMS,
        "split": split,
        "scope": sorted(scope),
        "seed": seed,
        "packages": package_versions(),
    }
    digest = hashlib.sha256(json.dumps(identity, default=str, sort_keys=True).encode())
    return f"logreg-{digest.hexdigest()[:12]}"


def partition(shots: pd.DataFrame) -> dict:
    return {
        "matches": int(shots["match_id"].nunique()),
        "shots": len(shots),
        "goals": int(shots["is_goal"].sum()),
        "first": str(shots["match_date"].min()),
        "last": str(shots["match_date"].max()),
    }


def _metrics(pipeline: Pipeline, train: pd.DataFrame, validation: pd.DataFrame) -> dict:
    baseline = train["is_goal"].mean()
    result = {"partitions": {"train": partition(train), "validation": partition(validation)}}
    for name, shots in (("train", train), ("validation", validation)):
        goal = shots["is_goal"].to_numpy()
        result[name] = {
            "baseline": summary(goal, np.full(len(goal), baseline)),
            "model": summary(goal, predict(pipeline, shots)),
        }
    names = pipeline[:-1].get_feature_names_out()
    model = pipeline[-1]
    result["coefficients"] = {"intercept": float(model.intercept_[0])} | {
        name: float(value) for name, value in zip(names, model.coef_[0], strict=True)
    }
    return result


def run_train(
    settings: Settings, engine: Engine, features: tuple[str, ...] = shot_features.FEATURES
) -> dict:
    """Train on the configured scope and register the model; return its registry entry.

    The same inputs give the same version, which is then left as it is (see registry.save).
    """
    scope = scope_keys(settings.competition_seasons)
    with pipeline_lock(engine) as conn:
        passed_core_build(conn)
        split = find_split(conn, scope)
        train, validation = development_shots(conn, scope, split)
        taken, scored = penalties = training_penalties(conn, scope, split)
        pipeline = fit(train, features)
        artifact = io.BytesIO()
        joblib.dump(pipeline, artifact)
        name = model_version(
            pd.concat([train, validation]), penalties, features, split, scope, settings.random_seed
        )
        entry = {
            "model_version": name,
            "model_type": "logistic_regression",
            "artifact_path": f"{name}.joblib",
            "feature_list": list(features),
            "training_scope": scope,
            "split": {
                "method": f"by match date, {TRAIN_PERCENT}% and {VALIDATION_PERCENT}% of matches",
                "train_end": str(split.train_end),
                "validation_end": str(split.validation_end),
                "seed": settings.random_seed,
            },
            "metrics": _metrics(pipeline, train, validation)
            | {
                "params": PARAMS,
                "feature_code_version": shot_features.FEATURE_CODE_VERSION,
                "penalties": {
                    "shots": taken,
                    "goals": scored,
                    "interval": list(wilson(scored, taken)),
                },
            },
            "package_versions": package_versions(),
            "penalty_xg": round(scored / taken, 6),
            "baseline_xg": round(float(train["is_goal"].mean()), 6),
        }
        registry.save(conn, settings.model_dir, entry, artifact.getvalue())
        conn.commit()
        return registry.get(conn, name)
