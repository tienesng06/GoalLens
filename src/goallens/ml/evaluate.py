"""The final evaluation: the only code that reads the test partition (SPEC §10.5, §11).

The test set answers one question once. If another version could be tried on the same matches, the
better of the two would be chosen by the test set, and its score would no longer be an estimate for
new matches. So a second version is refused unless --reopen-test says so, and that is recorded.
"""

import json
import logging
import subprocess
from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import Connection, Engine, text

from goallens.config import Settings
from goallens.load import pipeline_lock
from goallens.ml import ModelError, registry
from goallens.ml.dataset import Split, held_out_match_ids, held_out_shots
from goallens.ml.metrics import (
    bootstrap_means,
    error_groups,
    interval,
    log_losses,
    reliability,
    roc_points,
    summary,
)
from goallens.ml.report import evaluation_report
from goallens.ml.shot_features import distance_to_goal, shot_angle
from goallens.ml.train import partition, predict
from goallens.transform import passed_core_build

logger = logging.getLogger(__name__)

ROOT = Path(__file__).parents[3]


def code_commit(root: Path = ROOT) -> str:
    """The commit of the code that runs; refuses uncommitted changes in src/ or dbt/."""

    def git(*args: str) -> str:
        try:
            done = subprocess.run(
                ["git", *args], cwd=root, check=True, capture_output=True, text=True
            )
        except (FileNotFoundError, subprocess.CalledProcessError) as error:
            raise ModelError(f"git is needed to record the code's commit: {error}") from error
        return done.stdout.strip()

    if changed := git("status", "--porcelain", "--", "src", "dbt"):
        raise ModelError(f"commit the changes in src/ and dbt/ before evaluating:\n{changed}")
    return git("rev-parse", "HEAD")


def versions_that_saw(conn: Connection, match_ids: list[int], other_than: str) -> list[str]:
    """Other versions whose test set held any of these matches. Comparing cutoffs instead would let
    a cutoff moved by a day pass for a new test set."""
    evaluated = conn.execute(
        text(
            "SELECT model_version, metrics -> 'test' -> 'match_ids' FROM ml.model_registry "
            "WHERE metrics ? 'test' AND model_version <> :v ORDER BY trained_at"
        ),
        {"v": other_than},
    )
    return [name for name, seen in evaluated if set(seen) & set(match_ids)]


def measure(shots: pd.DataFrame, model: np.ndarray, baseline: float, seed: int) -> dict:
    """Every test metric, for the three predictions on the same shots."""
    goal, matches = shots["is_goal"].to_numpy(), shots["match_id"].to_numpy()
    predictions = {
        "baseline": np.full(len(shots), baseline),
        "model": model,
        "statsbomb": shots["statsbomb_xg"].to_numpy(),
    }
    losses = {"log_loss": log_losses, "brier": lambda goal, p: (p - goal) ** 2}
    metrics = {name: summary(goal, p) for name, p in predictions.items()}
    differences = {"baseline": {}, "statsbomb": {}}
    for loss, per_shot in losses.items():
        values = np.column_stack([per_shot(goal, p) for p in predictions.values()])
        samples = bootstrap_means(values, matches, seed)
        for i, name in enumerate(predictions):
            metrics[name][f"{loss}_interval"] = interval(samples[:, i])
        for i, name in ((0, "baseline"), (2, "statsbomb")):
            differences[name][loss] = {
                "difference": metrics["model"][loss] - metrics[name][loss],
                "interval": interval(samples[:, 1] - samples[:, i]),
            }
    return {
        "partition": partition(shots),
        "metrics": metrics,
        "model_minus": differences,
        "reliability": {name: reliability(goal, p) for name, p in predictions.items()},
        "roc": {name: roc_points(goal, p) for name, p in predictions.items()},
        "groups": error_groups(
            shots,
            model,
            distance_to_goal(shots["x"], shots["y"]),
            shot_angle(shots["x"], shots["y"]),
        ),
    }


def run_evaluate(
    settings: Settings,
    engine: Engine,
    model_version: str,
    report_dir: Path,
    reopen_test: bool = False,
) -> dict:
    """Measure a registered model on its test matches; store the metrics and write evaluation.md."""
    commit = code_commit()
    with pipeline_lock(engine) as conn:
        passed_core_build(conn)
        entry = registry.get(conn, model_version)
        split = Split(*(date.fromisoformat(entry["split"][k]) for k in Split._fields))
        scope = entry["training_scope"]
        match_ids = held_out_match_ids(conn, scope, split)
        seen_by = versions_that_saw(conn, match_ids, model_version)
        if seen_by and not reopen_test:
            raise ModelError(
                f"the test matches were already used to evaluate {', '.join(seen_by)}; a second "
                "look makes the test set part of model selection. --reopen-test does it anyway "
                "and records it"
            )
        pipeline = registry.load_artifact(settings.model_dir, entry)
        shots = held_out_shots(conn, scope, split)
        if shots["statsbomb_xg"].isna().any():
            raise ModelError("some test shots have no StatsBomb xG to compare with")
        test = measure(
            shots,
            predict(pipeline, shots),
            float(entry["baseline_xg"]),
            settings.random_seed,
        )
        evaluation = {
            "at": datetime.now(UTC).isoformat(timespec="seconds"),
            "commit": commit,
            "test_already_seen_by": seen_by,
        }
        earlier = entry["metrics"].get("test", {}).get("evaluations", [])
        test |= {"match_ids": match_ids, "evaluations": [*earlier, evaluation]}
        entry["metrics"]["test"] = test
        conn.execute(
            text(
                "UPDATE ml.model_registry SET metrics = CAST(:m AS jsonb) WHERE model_version = :v"
            ),
            {"m": json.dumps(entry["metrics"]), "v": model_version},
        )
        conn.commit()
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "evaluation.md").write_text(evaluation_report(entry))
    return test
