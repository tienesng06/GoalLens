"""A made-up league for the model tests: enough matches to split, train and evaluate.

Goals follow a known rule (closer and wider is better, headers are worse), so a working model must
beat the baseline. The StatsBomb-shaped fixtures have only two matches and stay as they are.
"""

from datetime import date, timedelta
from uuid import UUID

import numpy as np
import pandas as pd


def make_shots(matches: int = 60, per_match: int = 24, seed: int = 7) -> pd.DataFrame:
    """Rows of features.shot_model_input plus statsbomb_xg; two matches a day from 2015-09-01."""
    random = np.random.default_rng(seed)
    n = matches * per_match
    x, y = random.uniform(88, 119, n).round(1), random.uniform(18, 62, n).round(1)
    body_part = random.choice(["foot", "head", "other"], n, p=[0.8, 0.19, 0.01])
    distance = np.hypot(120 - x, y - 40)
    p = 1 / (1 + np.exp(-(1.2 - 0.16 * distance - 0.8 * (body_part == "head"))))
    match = np.repeat(np.arange(matches), per_match)
    return pd.DataFrame(
        {
            "shot_id": [str(UUID(int=i + 1)) for i in range(n)],
            "match_id": 5_000_000 + match,
            "match_date": [date(2015, 9, 1) + timedelta(days=int(m) // 2) for m in match],
            "competition_id": 2,
            "season_id": 27,
            "x": x,
            "y": y,
            "body_part": body_part,
            "shot_type": random.choice(["open_play", "free_kick"], n, p=[0.95, 0.05]),
            "play_pattern": random.choice(["Regular Play", "From Corner", "From Counter"], n),
            "under_pressure": random.random(n) < 0.2,
            "first_time": random.random(n) < 0.3,
            "one_on_one": random.random(n) < 0.05,
            "technique": random.choice(["Normal", "Volley"], n),
            "assist_type": random.choice(["pass", "cross", "none"], n),
            "score_diff_before_shot": random.integers(-2, 3, n),
            "is_goal": random.random(n) < p,
            "statsbomb_xg": p.round(6),
        }
    )
