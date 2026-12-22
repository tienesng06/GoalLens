"""ml.model_registry and the artifact files it vouches for (SPEC §7.6, §10.7).

Opening a joblib file can run code, so its bytes are checked against the registered SHA-256 before
they are unpickled. That guards against a wrong or damaged file, not against someone who can write
to both the directory and the database.
"""

import hashlib
import io
import json
import logging
from importlib.metadata import version
from pathlib import Path

import joblib
from sklearn.pipeline import Pipeline
from sqlalchemy import Connection, Engine, text

from goallens.config import Settings
from goallens.load import pipeline_lock
from goallens.ml import ModelError, shot_features

logger = logging.getLogger(__name__)

# How far a model refitted on another machine may be from the registered one.
TOLERANCE = 1e-6

INSERT = text("""
    INSERT INTO ml.model_registry (model_version, model_type, artifact_path, artifact_sha256,
        feature_list, training_scope, split, metrics, package_versions, penalty_xg, baseline_xg)
    VALUES (:model_version, :model_type, :artifact_path, :artifact_sha256,
        CAST(:feature_list AS jsonb), CAST(:training_scope AS jsonb), CAST(:split AS jsonb),
        CAST(:metrics AS jsonb), CAST(:package_versions AS jsonb), :penalty_xg, :baseline_xg)
""")
JSON_COLUMNS = ("feature_list", "training_scope", "split", "metrics", "package_versions")


def get(conn: Connection, model_version: str) -> dict:
    row = conn.execute(
        text("SELECT * FROM ml.model_registry WHERE model_version = :v"), {"v": model_version}
    )
    entry = row.mappings().one_or_none()
    if entry is None:
        raise ModelError(f"model {model_version} is not in ml.model_registry")
    return dict(entry)


def active_version(conn: Connection) -> str | None:
    return conn.scalar(text("SELECT model_version FROM ml.model_registry WHERE is_active"))


def _write(path: Path, artifact: bytes) -> None:
    """Replace the file in one step, so a crash never leaves half of it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(artifact)
    temporary.replace(path)


def _same_model(registered: dict, refitted: dict) -> bool:
    """Coefficients and training log loss agree within TOLERANCE."""
    old, new = registered["coefficients"], refitted["coefficients"]
    if old.keys() != new.keys():
        return False
    pairs = [(old[name], new[name]) for name in old]
    pairs.append(tuple(m["train"]["model"]["log_loss"] for m in (registered, refitted)))
    return all(abs(a - b) <= TOLERANCE for a, b in pairs)


def save(conn: Connection, model_dir: Path, entry: dict, artifact: bytes) -> None:
    """Register a new model, inactive, or restore the lost artifact of a registered one.

    A registered model keeps its row. A refit on another CPU gives the same model with other bytes:
    if it agrees with the registered metrics, the new checksum replaces the old one.
    """
    name, path = entry["model_version"], model_dir / entry["artifact_path"]
    sha256 = hashlib.sha256(artifact).hexdigest()
    known = conn.scalar(
        text("SELECT artifact_sha256 FROM ml.model_registry WHERE model_version = :v"), {"v": name}
    )
    if known is None:
        _write(path, artifact)
        row = {k: json.dumps(v) if k in JSON_COLUMNS else v for k, v in entry.items()}
        conn.execute(INSERT, row | {"artifact_sha256": sha256})
        logger.info("registered %s (inactive)", name)
        return
    if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == known:
        logger.info("%s is already registered; nothing changed", name)
        return
    if sha256 != known:
        if not _same_model(get(conn, name)["metrics"], entry["metrics"]):
            raise ModelError(
                f"the refitted {name} differs from the registered one by more than {TOLERANCE:g}; "
                "its artifact was not restored"
            )
        conn.execute(
            text("UPDATE ml.model_registry SET artifact_sha256 = :s WHERE model_version = :v"),
            {"s": sha256, "v": name},
        )
        logger.warning(
            "%s refitted with other bytes but the same coefficients and training log loss (within "
            "%g): SHA-256 updated from %s to %s",
            name,
            TOLERANCE,
            known,
            sha256,
        )
    _write(path, artifact)
    logger.info("restored the artifact of %s", name)


def load_artifact(model_dir: Path, entry: dict) -> Pipeline:
    """The fitted pipeline, only if the file is the registered one and matches its entry."""
    name, path = entry["model_version"], model_dir / entry["artifact_path"]
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        raise ModelError(f"{path} not found; run make train to restore it") from None
    if hashlib.sha256(data).hexdigest() != entry["artifact_sha256"]:
        raise ModelError(f"{path} is not the registered artifact of {name} (SHA-256 differs)")
    trained_with, installed = entry["package_versions"].get("scikit-learn"), version("scikit-learn")
    if trained_with != installed:
        raise ModelError(
            f"{name} was trained with scikit-learn {trained_with}, {installed} is installed; "
            "train a new model"
        )
    if entry["metrics"]["feature_code_version"] != shot_features.FEATURE_CODE_VERSION:
        raise ModelError(
            f"{name} was trained with other feature code than the current one; train a new model"
        )
    pipeline = joblib.load(io.BytesIO(data))
    if list(pipeline.feature_names_in_) != entry["feature_list"]:
        raise ModelError(f"the artifact of {name} has other features than its registry entry")
    return pipeline


def activate(settings: Settings, engine: Engine, model_version: str) -> None:
    """Make this the only active model. It must be evaluated and its artifact usable."""
    with pipeline_lock(engine) as conn:
        entry = get(conn, model_version)
        if "test" not in entry["metrics"]:
            raise ModelError(
                f"{model_version} has no test metrics; run goallens model evaluate {model_version}"
            )
        load_artifact(settings.model_dir, entry)
        # Two statements: the unique index allows no moment with two active models.
        conn.execute(text("UPDATE ml.model_registry SET is_active = false WHERE is_active"))
        conn.execute(
            text("UPDATE ml.model_registry SET is_active = true WHERE model_version = :v"),
            {"v": model_version},
        )
        conn.commit()
