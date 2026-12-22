"""Batch scoring: the active model's xG for every shot, into ml.shot_predictions (SPEC §7.6)."""

import logging

from sqlalchemy import Engine, text

from goallens.config import Settings
from goallens.load import pipeline_lock
from goallens.ml import registry
from goallens.ml.dataset import all_shots
from goallens.ml.train import predict
from goallens.transform import passed_core_build

logger = logging.getLogger(__name__)

# Reloading a match can replace its shots. Predictions of every version go, or the relationship test
# would fail for a model nobody uses.
DELETE_ORPHANS = text("""
    DELETE FROM ml.shot_predictions AS p
    WHERE NOT EXISTS (SELECT FROM core.fact_shots AS s WHERE s.shot_id = p.shot_id)
""")

INSERT_MODEL = text("""
    INSERT INTO ml.shot_predictions
        (shot_id, model_version, predicted_xg, method, run_id, core_invocation_id)
    SELECT shot_id::uuid, :version, round(xg::numeric, 6), 'model', :run_id, :invocation_id
    FROM unnest(CAST(:shot_ids AS text[]), CAST(:xg AS float8[])) AS s (shot_id, xg)
""")

INSERT_CONSTANTS = text("""
    INSERT INTO ml.shot_predictions
        (shot_id, model_version, predicted_xg, method, run_id, core_invocation_id)
    SELECT s.shot_id, r.model_version,
        CASE WHEN s.is_penalty THEN r.penalty_xg ELSE r.baseline_xg END,
        CASE WHEN s.is_penalty THEN 'penalty_rate' ELSE 'baseline_rate' END,
        :run_id, :invocation_id
    FROM core.fact_shots AS s
    INNER JOIN ml.model_registry AS r ON r.model_version = :version
    WHERE s.is_penalty OR NOT s.has_valid_location
""")


def run_score(settings: Settings, engine: Engine) -> dict:
    """Replace the active model's predictions in one transaction; return what was done.

    Without an active model it only removes orphans: the marts then use StatsBomb's xG.
    """
    with pipeline_lock(engine) as conn:
        core = passed_core_build(conn)
        result = {"orphans_deleted": conn.execute(DELETE_ORPHANS).rowcount, "model_version": None}
        version = registry.active_version(conn)
        if version is None:
            logger.info("no active model: nothing to score, the marts will use StatsBomb's xG")
        else:
            pipeline = registry.load_artifact(settings.model_dir, registry.get(conn, version))
            shots = all_shots(conn)
            params = {"version": version, **core._asdict()}
            conn.execute(
                text("DELETE FROM ml.shot_predictions WHERE model_version = :version"), params
            )
            scored = conn.execute(
                INSERT_MODEL,
                params
                | {"shot_ids": shots["shot_id"].tolist(), "xg": predict(pipeline, shots).tolist()},
            ).rowcount
            constants = conn.execute(INSERT_CONSTANTS, params).rowcount
            result |= {"model_version": version, "scored": scored, "constants": constants}
        conn.commit()
        return result
