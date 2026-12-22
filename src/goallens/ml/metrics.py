"""Metrics of predicted probabilities (SPEC §11). Everything returned is plain JSON."""

from itertools import pairwise
from math import sqrt

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score, roc_curve

BINS = 10
RESAMPLES = 2_000
SMALL_GROUP = 30
ROC_GRID = (0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.7)
EDGES = {
    "distance": (0, 6, 12, 18, 24, 200),
    "angle": (0, 0.2, 0.3, 0.45, 0.7, np.pi + 1e-9),
}


def log_losses(goal: np.ndarray, p: np.ndarray) -> np.ndarray:
    """Log loss of each shot; its mean is the log loss."""
    p = np.clip(p, 1e-15, 1 - 1e-15)
    return -np.where(goal, np.log(p), np.log(1 - p))


def summary(goal: np.ndarray, p: np.ndarray) -> dict:
    return {
        "log_loss": float(log_losses(goal, p).mean()),
        "brier": float(((p - goal) ** 2).mean()),
        "roc_auc": float(roc_auc_score(goal, p)),
        "mean_xg": float(p.mean()),
    }


def wilson(goals: int, shots: int) -> tuple[float, float]:
    """95% confidence interval of a goal rate; holds for small samples and rates near 0 or 1."""
    z = 1.959964
    rate, spread = goals / shots, z * z / shots
    centre = (rate + spread / 2) / (1 + spread)
    half = z * sqrt(rate * (1 - rate) / shots + spread / shots / 4) / (1 + spread)
    return max(0.0, centre - half), min(1.0, centre + half)


def reliability(goal: np.ndarray, p: np.ndarray) -> list[dict]:
    """Mean prediction and observed goal rate in bins of equally many shots; a constant prediction
    has a single bin."""
    order = np.argsort(p, kind="stable")
    bins = [order] if p.min() == p.max() else np.array_split(order, BINS)
    rows = []
    for index in bins:
        shots, goals = len(index), int(goal[index].sum())
        low, high = wilson(goals, shots)
        rows.append(
            {
                "shots": shots,
                "goals": goals,
                "predicted": float(p[index].mean()),
                "observed": goals / shots,
                "low": low,
                "high": high,
            }
        )
    return rows


def roc_points(goal: np.ndarray, p: np.ndarray) -> list[list[float]]:
    """[false positive rate, true positive rate] at every threshold that bends the curve."""
    false_positive, true_positive, _ = roc_curve(goal, p)
    return np.column_stack([false_positive, true_positive]).round(5).tolist()


def bootstrap_means(values: np.ndarray, match_ids: np.ndarray, seed: int) -> np.ndarray:
    """Means of each column of `values` over RESAMPLES resamples of whole matches.

    Shots of one match share the game state, the goalkeeper and the weather, so they are not
    independent: drawing single shots would give intervals that are too narrow.
    """
    _, match = np.unique(match_ids, return_inverse=True)
    matches = match.max() + 1
    totals = np.zeros((matches, values.shape[1]))
    np.add.at(totals, match, values)
    shots = np.bincount(match)
    drawn = np.random.default_rng(seed).multinomial(
        matches, np.full(matches, 1 / matches), size=RESAMPLES
    )
    return (drawn @ totals) / (drawn @ shots)[:, None]


def interval(samples: np.ndarray) -> list[float]:
    """95% interval of bootstrap samples."""
    return np.percentile(samples, [2.5, 97.5]).tolist()


def error_groups(shots: pd.DataFrame, p: np.ndarray, distance, angle) -> list[dict]:
    """Shots, goals, xG and log loss per distance band, angle band, body part and shot type."""

    def bands(values, edges):
        top = len(edges) - 2
        labels = [
            f"{low:g}+" if i == top else f"{low:g} to {high:g}"
            for i, (low, high) in enumerate(pairwise(edges))
        ]
        return pd.cut(values, edges, labels=labels, right=False)

    goal = shots["is_goal"].to_numpy()
    frame = pd.DataFrame(
        {
            "distance": bands(distance, EDGES["distance"]),
            "angle": bands(angle, EDGES["angle"]),
            "body_part": shots["body_part"],
            "shot_type": shots["shot_type"],
            "goal": goal,
            "xg": p,
            "statsbomb_xg": shots["statsbomb_xg"],
            "loss": log_losses(goal, p),
        }
    )
    rows = []
    for dimension in ("distance", "angle", "body_part", "shot_type"):
        for name, group in frame.groupby(dimension, observed=True):
            rows.append(
                {
                    "dimension": dimension,
                    "group": str(name),
                    "shots": len(group),
                    "goals": int(group["goal"].sum()),
                    "xg": float(group["xg"].sum()),
                    "statsbomb_xg": float(group["statsbomb_xg"].sum()),
                    "log_loss": float(group["loss"].mean()),
                    "small": len(group) < SMALL_GROUP,
                }
            )
    return rows
