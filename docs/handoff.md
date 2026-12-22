# Handoff

Current state of the project for a new session. Rules for this file are in
[CLAUDE.md](../CLAUDE.md#handoff-file).

**Last updated:** 2026-12-22, M2 finished by the builder; waiting for review

## Milestones

| Milestone | State | Evidence and explanation |
|---|---|---|
| M0 Foundation | Done | [00_foundation.md](modules/00_foundation.md), commit `46b0cc8` |
| M1 Extract and raw layer | Done, reviewed | [01_extract_raw.md](modules/01_extract_raw.md), commit `6eb1b03`: 49 tests; 380 matches, 1,313,773 events, 9,908 shots; 988 shot goals + 38 own goals = 1,026 |
| M2 Staging and core | Done, not reviewed | [02_staging_core.md](modules/02_staging_core.md), plan [plans/m2.md](plans/m2.md). `make lint test`: 72 tests. `make transform` on PL 2015/16: 145 pass, 1 warn (the off-pitch corner goal); 760/760 scores reconcile; PL `full` |
| M3 to M6 | Not started | SPEC §15 |

## In progress

Nothing. M3 starts after the M2 review and the owner's go-ahead.

## Known limits and open questions

- The `goals` total printed by `goallens load` includes shootout goals. PL 2015/16 has none.
- `dbt build` replaces a core table before its tests run; a failing test skips downstream models
  but does not restore the old table (M2 doc, section 3).
- `transform.py` finds the dbt project relative to the source checkout; M5 must set it for the
  Airflow image (`shortcut:` comment).
- Running `make test` and `make transform` at the same time in one checkout shares
  `dbt/goallens/target/`; the reviewer uses its own clone.
- Player-minutes lost by sent-off teams measure 1,988.1; the plan's prototype said 1,979. The
  prototype code is not in the repository, so the 9.1-minute gap is unexplained. Hand calculations
  and the 11 × duration test agree with the tables.
- One pipeline run across all Airflow tasks: to be decided in M5.

## Check the state

```bash
make up migrate test
make transform
git log --oneline -10
```
