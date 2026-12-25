# Model evaluation

Written by `goallens model evaluate logreg-7a06c100e7bb`. Model: logistic regression on `distance_to_goal`, `shot_angle`, `body_part`, `shot_type`, `play_pattern`, `under_pressure`, `first_time`, `technique`, `assist_type`. Non-penalty shots with a valid location only.

## Test set use

| Evaluated at (UTC) | Code commit | Test matches already used by |
|---|---|---|
| 2026-12-22T14:01:34+00:00 | `d7454b84ab96` | none |

## Partitions

| Partition | First match | Last match | Matches | Shots | Goals | Goal rate |
|---|---|---|---|---|---|---|
| train | 2015-08-08 | 2016-02-27 | 266 | 6812 | 611 | 8.97% |
| validation | 2016-02-28 | 2016-04-10 | 57 | 1453 | 146 | 10.05% |
| test | 2016-04-13 | 2016-05-17 | 57 | 1551 | 156 | 10.06% |

## Test metrics

95% intervals from 2,000 bootstrap resamples of whole matches: shots of one match are not independent, so resampling single shots would make the intervals too narrow. Lower log loss and Brier score are better.

| Prediction | Log loss | 95% interval | Brier | 95% interval | ROC-AUC | Mean xG |
|---|---|---|---|---|---|---|
| Baseline | 0.3271 | 0.2943 to 0.3611 | 0.0906 | 0.0790 to 0.1026 | 0.500 | 0.0897 |
| Logistic Regression | 0.2807 | 0.2524 to 0.3128 | 0.0802 | 0.0705 to 0.0909 | 0.767 | 0.0885 |
| StatsBomb xG | 0.2688 | 0.2376 to 0.3020 | 0.0757 | 0.0656 to 0.0868 | 0.788 | 0.0936 |

Model minus the other, on the same resamples (negative: the model is better):

| Compared with | Metric | Difference | 95% interval | The model is |
|---|---|---|---|---|
| Baseline | Log loss | -0.0464 | -0.0627 to -0.0300 | better |
| Baseline | Brier | -0.0104 | -0.0151 to -0.0058 | better |
| StatsBomb xG | Log loss | +0.0119 | 0.0026 to 0.0213 | worse |
| StatsBomb xG | Brier | +0.0045 | 0.0017 to 0.0076 | worse |

Training and validation log loss: train 0.2517 (baseline 0.3018); validation 0.2859 (baseline 0.3268).

## Reliability

Bins of equally many shots, by prediction; the interval is Wilson's 95% for the observed rate. The baseline is one constant, so it has one point and a ROC-AUC of 0.5.

![Reliability diagram and ROC curve](figures/model_evaluation.png)

### Baseline

| Shots | Goals | Mean prediction | Observed rate | 95% interval |
|---|---|---|---|---|
| 1551 | 156 | 0.0897 | 0.1006 | 0.087 to 0.117 |

### Logistic Regression

| Shots | Goals | Mean prediction | Observed rate | 95% interval |
|---|---|---|---|---|
| 156 | 2 | 0.0127 | 0.0128 | 0.004 to 0.046 |
| 155 | 1 | 0.0226 | 0.0065 | 0.001 to 0.036 |
| 155 | 8 | 0.0315 | 0.0516 | 0.026 to 0.099 |
| 155 | 8 | 0.0415 | 0.0516 | 0.026 to 0.099 |
| 155 | 10 | 0.0516 | 0.0645 | 0.035 to 0.115 |
| 155 | 13 | 0.0632 | 0.0839 | 0.050 to 0.138 |
| 155 | 16 | 0.0788 | 0.1032 | 0.065 to 0.161 |
| 155 | 12 | 0.1058 | 0.0774 | 0.045 to 0.130 |
| 155 | 29 | 0.1544 | 0.1871 | 0.134 to 0.256 |
| 155 | 57 | 0.3240 | 0.3677 | 0.296 to 0.446 |

### StatsBomb xG

| Shots | Goals | Mean prediction | Observed rate | 95% interval |
|---|---|---|---|---|
| 156 | 4 | 0.0110 | 0.0256 | 0.010 to 0.064 |
| 155 | 3 | 0.0225 | 0.0194 | 0.007 to 0.055 |
| 155 | 2 | 0.0302 | 0.0129 | 0.004 to 0.046 |
| 155 | 4 | 0.0390 | 0.0258 | 0.010 to 0.064 |
| 155 | 9 | 0.0480 | 0.0581 | 0.031 to 0.107 |
| 155 | 13 | 0.0592 | 0.0839 | 0.050 to 0.138 |
| 155 | 18 | 0.0761 | 0.1161 | 0.075 to 0.176 |
| 155 | 15 | 0.1015 | 0.0968 | 0.060 to 0.154 |
| 155 | 30 | 0.1596 | 0.1935 | 0.139 to 0.263 |
| 155 | 58 | 0.3896 | 0.3742 | 0.302 to 0.453 |

## ROC

True positive rate at a given false positive rate.

| Prediction | FPR 0.05 | FPR 0.1 | FPR 0.2 | FPR 0.3 | FPR 0.4 | FPR 0.5 | FPR 0.7 |
|---|---|---|---|---|---|---|---|
| Baseline | 0.050 | 0.100 | 0.200 | 0.300 | 0.400 | 0.500 | 0.700 |
| Logistic Regression | 0.250 | 0.436 | 0.596 | 0.660 | 0.782 | 0.846 | 0.929 |
| StatsBomb xG | 0.333 | 0.429 | 0.609 | 0.712 | 0.821 | 0.865 | 0.942 |

## Error analysis

Distance in pitch units, angle in radians. Groups under 30 shots are marked small: read nothing into them.

| Dimension | Group | Shots | Goals | Model xG | StatsBomb xG | Log loss | Note |
|---|---|---|---|---|---|---|---|
| distance | 0 to 6 | 48 | 15 | 18.2 | 18.5 | 0.5938 |  |
| distance | 6 to 12 | 324 | 62 | 47.5 | 50.8 | 0.4384 |  |
| distance | 12 to 18 | 360 | 47 | 38.5 | 43.0 | 0.3688 |  |
| distance | 18 to 24 | 358 | 20 | 20.6 | 20.3 | 0.2219 |  |
| distance | 24+ | 461 | 12 | 12.5 | 12.7 | 0.1140 |  |
| angle | 0 to 0.2 | 69 | 2 | 2.6 | 0.7 | 0.1121 |  |
| angle | 0.2 to 0.3 | 501 | 15 | 18.1 | 15.4 | 0.1294 |  |
| angle | 0.3 to 0.45 | 468 | 43 | 35.1 | 39.5 | 0.3022 |  |
| angle | 0.45 to 0.7 | 289 | 42 | 32.0 | 38.8 | 0.3736 |  |
| angle | 0.7+ | 224 | 54 | 49.4 | 50.8 | 0.5060 |  |
| body_part | foot | 1287 | 126 | 106.9 | 114.7 | 0.2729 |  |
| body_part | head | 264 | 30 | 30.4 | 30.5 | 0.3186 |  |
| shot_type | free_kick | 77 | 6 | 4.4 | 3.3 | 0.2775 |  |
| shot_type | open_play | 1474 | 150 | 132.9 | 141.9 | 0.2808 |  |

## Coefficients

Numeric features are standardised; categories are one-hot encoded.

| Term | Coefficient |
|---|---|
| `assist_type_cross` | -0.2857 |
| `assist_type_cut_back` | -0.6679 |
| `assist_type_none` | +0.1450 |
| `assist_type_pass` | +0.0167 |
| `assist_type_set_piece` | -0.0738 |
| `assist_type_through_ball` | +0.8657 |
| `body_part_foot` | +0.2933 |
| `body_part_head` | -0.6208 |
| `body_part_other` | +0.3276 |
| `distance_to_goal` | -0.9469 |
| `first_time` | +0.0498 |
| `intercept` | -2.3259 |
| `play_pattern_From Corner` | -0.5966 |
| `play_pattern_From Counter` | +0.4008 |
| `play_pattern_From Free Kick` | -0.1757 |
| `play_pattern_From Goal Kick` | +0.0680 |
| `play_pattern_From Keeper` | -0.1257 |
| `play_pattern_From Kick Off` | +0.5681 |
| `play_pattern_From Throw In` | +0.0732 |
| `play_pattern_Other` | -0.2239 |
| `play_pattern_Regular Play` | +0.0118 |
| `shot_angle` | +0.4226 |
| `shot_type_free_kick` | +0.4627 |
| `shot_type_open_play` | -0.4627 |
| `technique_Backheel` | -0.1257 |
| `technique_Diving Header` | +1.3378 |
| `technique_Half Volley` | -0.4959 |
| `technique_Lob` | +0.9650 |
| `technique_Normal` | +0.0178 |
| `technique_Overhead Kick` | -1.2312 |
| `technique_Volley` | -0.4678 |
| `under_pressure` | -0.2080 |

## Shots the model does not score

Penalties get the training conversion rate, 55 of 63 = 0.8730 (95% interval 0.769 to 0.934): a small sample. Shots with a location outside the pitch get the training goal rate, 0.0897.

## Limits

- StatsBomb's xG is a reference, not a rival. Whether their model was trained on these matches is unknown, and it can use information this one lacks, such as where the goalkeeper and defenders stand.
- One season of one league. The test set is its last weeks, which can differ.
- The dashboard scores every shot with this one model, training shots included. Its total on the training set equals the goals scored there, up to the solver's tolerance, so a season total close to the goals scored is no evidence for the model. Only the test metrics above are.
