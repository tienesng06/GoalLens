"""Decide which optional features the model gets, on the validation partition (SPEC §10.3).

The rule was fixed before the first run: features are tried in the order of EXPERIMENTS, each added
to the set kept so far, and one is kept only if the one-sided 95% lower bound of the validation log
loss reduction is above 0. With 146 goals in validation a smaller log loss alone may be noise.
"""

from pathlib import Path

import numpy as np
from sqlalchemy import Engine

from goallens.config import Settings
from goallens.load import pipeline_lock
from goallens.ml.dataset import development_shots, find_split, scope_keys
from goallens.ml.metrics import RESAMPLES, bootstrap_means, log_losses
from goallens.ml.shot_features import BASE_FEATURES, EXPERIMENTS
from goallens.ml.train import PARAMS, fit, predict
from goallens.transform import passed_core_build


def lower_bound(old: np.ndarray, new: np.ndarray, match_ids: np.ndarray, seed: int) -> float:
    """One-sided 95% lower bound of the mean reduction from per-shot losses `old` to `new`."""
    samples = bootstrap_means((old - new)[:, None], match_ids, seed)
    return float(np.percentile(samples, 5))


def try_features(train, validation, seed: int) -> list[dict]:
    """One row for the base set and one per optional feature, kept or not."""
    goal, matches = validation["is_goal"].to_numpy(), validation["match_id"].to_numpy()

    def losses(features: tuple[str, ...]) -> np.ndarray:
        return log_losses(goal, predict(fit(train, features), validation))

    kept = BASE_FEATURES
    best = losses(kept)
    rows = [{"feature": None, "log_loss": float(best.mean())}]
    for feature in EXPERIMENTS:
        candidate = losses((*kept, feature))
        low = lower_bound(best, candidate, matches, seed)
        rows.append(
            {
                "feature": feature,
                "log_loss": float(candidate.mean()),
                "reduction": float((best - candidate).mean()),
                "lower_bound": low,
                "kept": low > 0,
            }
        )
        if low > 0:
            kept, best = (*kept, feature), candidate
    return rows


def report(rows: list[dict], split, seed: int) -> str:
    lines = [
        "# Feature experiments",
        "",
        "Written by `goallens model experiment`. Trained on matches up to "
        f"{split.train_end}, compared on validation matches up to {split.validation_end}. The test "
        "matches were not read.",
        "",
        "Rule, fixed before the first run: each feature is added to the set kept so far, in this "
        "order, and kept only if the one-sided 95% lower bound of the log loss reduction is above "
        f"0 ({RESAMPLES:,} bootstrap resamples of whole matches, seed {seed}). Four features tried "
        "at 5% each can still let one in by chance (up to about 19% if they were independent).",
        "",
        f"Model parameters, also fixed before: `{PARAMS}`.",
        "",
        "| Feature added | Validation log loss | Reduction | 95% lower bound | Decision |",
        "|---|---|---|---|---|",
        f"| none (base set: {', '.join(BASE_FEATURES)}) | {rows[0]['log_loss']:.5f} | | | |",
    ]
    lines += [
        f"| `{r['feature']}` | {r['log_loss']:.5f} | {r['reduction']:+.5f} | "
        f"{r['lower_bound']:+.5f} | {'kept' if r['kept'] else 'rejected'} |"
        for r in rows[1:]
    ]
    return "\n".join(lines) + "\n"


def run_experiment(settings: Settings, engine: Engine, report_dir: Path) -> list[dict]:
    """Try the optional features and write experiments.md; FEATURES is then edited by hand."""
    scope = scope_keys(settings.competition_seasons)
    with pipeline_lock(engine) as conn:
        passed_core_build(conn)
        split = find_split(conn, scope)
        train, validation = development_shots(conn, scope, split)
    rows = try_features(train, validation, settings.random_seed)
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "experiments.md").write_text(report(rows, split, settings.random_seed))
    return rows
