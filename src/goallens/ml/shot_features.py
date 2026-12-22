"""Model features: the allowlist and the geometry, shared by training and scoring (SPEC §10.3)."""

import numpy as np
import pandas as pd

# Part of the model's identity (train.model_version). Raise it whenever a change below alters the
# value of any feature: versions are hashed from raw inputs, not from these results.
FEATURE_CODE_VERSION = 1

GOAL_X, GOAL_Y = 120, 40
POST = 4  # half the distance between the posts

# Feature -> the columns of features.shot_model_input it is made from.
SOURCES = {
    "distance_to_goal": ("x", "y"),
    "shot_angle": ("x", "y"),
    "body_part": ("body_part",),
    "shot_type": ("shot_type",),
    "play_pattern": ("play_pattern",),
    "under_pressure": ("under_pressure",),
    "first_time": ("first_time",),
    "one_on_one": ("one_on_one",),
    "technique": ("technique",),
    "assist_type": ("assist_type",),
    "score_diff_before_shot": ("score_diff_before_shot",),
}
NUMERIC = ("distance_to_goal", "shot_angle", "score_diff_before_shot")
FLAGS = ("under_pressure", "first_time", "one_on_one")

BASE_FEATURES = (
    "distance_to_goal",
    "shot_angle",
    "body_part",
    "shot_type",
    "play_pattern",
    "under_pressure",
    "first_time",
)
# Tried one at a time in this order, by the rule in experiment.py.
EXPERIMENTS = ("one_on_one", "technique", "assist_type", "score_diff_before_shot")
# What goallens train uses: the base set and what reports/experiments.md kept.
FEATURES = (*BASE_FEATURES, "technique", "assist_type")


def distance_to_goal(x, y):
    """Distance to the centre of the goal, in pitch units (about a yard)."""
    return np.hypot(GOAL_X - x, y - GOAL_Y)


def shot_angle(x, y):
    """Angle between the lines to the two posts, in radians: 0 from the byline, pi on the goal line.

    atan2 of the cross and dot products of those lines, so it needs no special case at x = 120.
    """
    dx, dy = GOAL_X - x, y - GOAL_Y
    return np.arctan2(2 * POST * dx, dx**2 + dy**2 - POST**2)


def build_features(shots: pd.DataFrame, features: tuple[str, ...]) -> pd.DataFrame:
    """The given features and nothing else, whatever other columns `shots` has."""
    if unknown := set(features) - set(SOURCES):
        raise ValueError(f"not in the feature allowlist: {sorted(unknown)}")
    if not (shots["x"].between(0, GOAL_X) & shots["y"].between(0, 2 * GOAL_Y)).all():
        raise ValueError("every shot needs a location inside the pitch")
    columns = {}
    for name in features:
        if name == "distance_to_goal":
            columns[name] = distance_to_goal(shots["x"], shots["y"])
        elif name == "shot_angle":
            columns[name] = shot_angle(shots["x"], shots["y"])
        elif name in NUMERIC or name in FLAGS:
            columns[name] = shots[name].astype(float)
        else:
            columns[name] = shots[name].astype(object).where(shots[name].notna(), "unknown")
    return pd.DataFrame(columns, index=shots.index)
