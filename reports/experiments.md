# Feature experiments

Written by `goallens model experiment`. Trained on matches up to 2016-02-27, compared on validation matches up to 2016-04-10. The test matches were not read.

Rule, fixed before the first run: each feature is added to the set kept so far, in this order, and kept only if the one-sided 95% lower bound of the log loss reduction is above 0 (2,000 bootstrap resamples of whole matches, seed 42). Four features tried at 5% each can still let one in by chance (up to about 19% if they were independent).

Model parameters, also fixed before: `{'alpha': 1.0, 'solver': 'newton-cholesky', 'tol': 1e-08, 'max_iter': 10000}`.

| Feature added | Validation log loss | Reduction | 95% lower bound | Decision |
|---|---|---|---|---|
| none (base set: distance_to_goal, shot_angle, body_part, shot_type, play_pattern, under_pressure, first_time) | 0.29353 | | | |
| `one_on_one` | 0.29194 | +0.00159 | -0.00123 | rejected |
| `technique` | 0.28971 | +0.00381 | +0.00071 | kept |
| `assist_type` | 0.28588 | +0.00384 | +0.00026 | kept |
| `score_diff_before_shot` | 0.28610 | -0.00023 | -0.00107 | rejected |
