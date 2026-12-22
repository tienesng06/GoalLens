"""Geometry and the feature allowlist (SPEC §4.4, §10.3)."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

from goallens.ml import shot_features as sf
from tests.synthetic_shots import make_shots

CORE_YML = Path(__file__).parents[2] / "dbt/goallens/models/core/_core.yml"


@pytest.mark.parametrize(
    ("x", "y", "distance", "angle"),
    [
        (108, 40, 12, 2 * np.arctan(4 / 12)),  # the penalty spot: 0.6435 rad
        (120, 40, 0, np.pi),  # on the goal line between the posts
        (120, 1, 39, 0),  # on the byline
        (117, 36, 5, np.arctan(8 / 3)),  # straight in front of a post: 3 out, posts 8 apart
        (117, 44, 5, np.arctan(8 / 3)),  # its mirror image
    ],
)
def test_geometry_by_hand(x, y, distance, angle):
    assert sf.distance_to_goal(x, y) == pytest.approx(distance)
    assert sf.shot_angle(x, y) == pytest.approx(angle)


def test_feature_values_are_those_of_the_declared_code_version():
    """If this fails because a feature's formula changed on purpose, raise FEATURE_CODE_VERSION and
    then update the values: the version of a model is hashed from raw inputs and that number.
    The values come from the law of cosines on the triangle shot, post, post."""
    shots = pd.DataFrame(
        {
            "x": [100.3, 111.0],
            "y": [30.2, 47.5],
            "body_part": ["head", None],
            "under_pressure": [True, False],
            "score_diff_before_shot": [-1, 2],
        }
    )
    names = ("distance_to_goal", "shot_angle", "body_part", "under_pressure")
    built = sf.build_features(shots, (*names, "score_diff_before_shot"))
    assert sf.FEATURE_CODE_VERSION == 1
    assert built["distance_to_goal"].tolist() == pytest.approx([22.002954, 11.715375], abs=1e-6)
    assert built["shot_angle"].tolist() == pytest.approx([0.324740, 0.535859], abs=1e-6)
    assert built["body_part"].tolist() == ["head", "unknown"]
    assert built["under_pressure"].tolist() == [1.0, 0.0]
    assert built["score_diff_before_shot"].tolist() == [-1.0, 2.0]


def forbidden_columns() -> set[str]:
    """SPEC §4.4, plus every column the core schema tags post_shot."""
    listed = {"is_goal", "outcome_name", "end_x", "end_y", "end_z", "statsbomb_xg"}
    listed |= {"related_events", "match_id", "player_id", "team_id", "event_id", "shot_id"}
    listed |= {"home_score", "away_score", "match_date"}
    models = yaml.safe_load(CORE_YML.read_text())["models"]
    tagged = {
        column["name"]
        for model in models
        for column in model.get("columns", [])
        if (column.get("meta") or {}).get("post_shot")
    }
    assert {"deflected", "saved_to_post"} <= tagged  # the YAML was read as intended
    return listed | tagged


def test_no_feature_is_or_uses_a_forbidden_column():
    used = set(sf.SOURCES) | {column for columns in sf.SOURCES.values() for column in columns}
    assert not used & forbidden_columns()
    assert set(sf.BASE_FEATURES) | set(sf.EXPERIMENTS) == set(sf.SOURCES)
    assert set(sf.BASE_FEATURES) <= set(sf.FEATURES) <= set(sf.SOURCES)


def test_only_the_named_features_are_built():
    shots = make_shots(4)
    assert list(sf.build_features(shots, sf.FEATURES).columns) == list(sf.FEATURES)
    with pytest.raises(ValueError, match="statsbomb_xg"):
        sf.build_features(shots, (*sf.FEATURES, "statsbomb_xg"))


@pytest.mark.parametrize("bad", [{"x": 120.2, "y": 1.0}, {"x": None, "y": 40.0}])
def test_a_shot_without_a_valid_location_is_refused(bad):
    with pytest.raises(ValueError, match="inside the pitch"):
        sf.build_features(pd.DataFrame([bad]), ("distance_to_goal",))
