# 09. The test set is opened once, and `TRAIN_SCOPE` is separate from `SCOPE`

**Status:** accepted (M4 and M5)

## Context
A test result means something only if no choice was made from it. Two things could spoil it by accident:
measuring model after model on the same matches, and a model that changes because more leagues were loaded.

## Decision
- Experiments and training read through a query that stops before the test matches. Only
  `goallens model evaluate` reads them, and it refuses a second version on matches already used.
  `--reopen-test` overrides this and is recorded in the registry and the report.
- `TRAIN_SCOPE` says what the model learns from, `SCOPE` what is loaded. The model version is a hash of its
  training input, so loading a league changes neither.
- No metric of the model is computed on La Liga, Serie A, Ligue 1 or the Bundesliga.

## Consequences
- The test log loss of 0.2807 comes from one look, for `logreg-7a06c100e7bb`.
- A better model needs other test matches. The other leagues are still clean and can serve.
- Until then, the model's quality on those leagues is unknown, and the dashboard says so.
- Evaluating the same version again, on a new machine for example, chooses nothing and is allowed.

See SPEC [§10.5](../../SPEC.md#105-split) and [reports/evaluation.md](../../reports/evaluation.md).
