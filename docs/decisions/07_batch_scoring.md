# 07. Score shots in batch, not in the dashboard

**Status:** accepted (M4)

## Context
The dashboard shows xG per shot, player, club and league. It could load the model and compute xG on each
page, or read values computed before.

## Decision
`goallens score` writes one prediction per shot to `ml.shot_predictions`, and the marts are built from it.
The dashboard only reads tables.

## Consequences
- Every page shows the same xG for a shot, and dbt can test the totals.
- The model file is opened in one place, which checks its checksum first.
- After activating a model, `make score marts` must run. `marts` refuses to build if the active model has
  not scored the latest build, and the dashboard warns when the marts are out of date.
- One mart never mixes sources: xG is StatsBomb's for every shot, or the active model's for every shot.

See SPEC [§10](../../SPEC.md#10-ml-methodology) and [plans/m4.md](../plans/m4.md).
