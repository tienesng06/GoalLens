# Handoff

Current state of the project for a new session. Rules for this file are in
[CLAUDE.md](../CLAUDE.md#handoff-file).

**Last updated:** 2026-12-22, M2 fixtures and transform tests committed; real-data verification and docs next

## Milestones

| Milestone | State | Evidence and explanation |
|---|---|---|
| M0 Foundation | Done | [00_foundation.md](modules/00_foundation.md), commit `46b0cc8` |
| M1 Extract and raw layer | Done, reviewed | [01_extract_raw.md](modules/01_extract_raw.md), commit `6eb1b03`: 49 tests; 380 matches, 1,313,773 events, 9,908 shots; 988 shot goals + 38 own goals = 1,026 |
| M2 Staging and core | Plan approved, in progress | [plans/m2.md](plans/m2.md), tasks below |
| M3 to M6 | Not started | SPEC §15 |

## In progress: M2

The approved plan, with its decisions, expected numbers and verification steps, is
[plans/m2.md](plans/m2.md).

### Tasks

- [x] Step 0, own commit: load stats counted rolled-back work. `_Run.transaction()` adds
  `files_registered`, `rejected` and `drift` only after the commit. Proof:
  `test_stats_count_only_committed_work` (fails on `69a2dff`, passes now; 50 tests)
- [x] dbt project, sources, seed, dependency group. Proof: `dbt seed` and `dbt test` on the
  real DB pass (15 source and seed tests); `uv sync --locked` installs dev and dbt. By hand:
  `set -a; . ./.env; set +a; cd dbt/goallens && uv run dbt build --profiles-dir .`
- [x] Staging models (6 views). Proof: `dbt build --select staging` on the real DB, 52 pass;
  13,678 lineup rows; shot types 9,415 / 401 / 91 / 1
- [x] Core models, `minutes_played`, `coverage_class`. Proof: full `dbt build` on the real DB,
  111 pass in 16 s; row counts match the plan's expected numbers. Deviation: a 7th staging
  model `stg_starting_xi` flattens the `Starting XI` lineup, which `stg_events` does not carry
- [x] dbt tests, including score reconciliation per match and team. Proof: full `dbt build`
  on the real DB, 145 pass, 1 warn (`fact_shots_location_in_pitch`: the corner shot at
  [120.2, 1.0]), 17 s. Deviation: the `''` name check is a singular test, not a generic one
  (one use only). All 59 real dismissals happen on the pitch, so the off-pitch card rule is
  covered only by the fixture
- [x] `meta.dq_results` and `goallens transform`. Proof: `make migrate transform` on the real DB
  exits 0 in 22 s; `dq_results` holds 146 rows for run `93d49f9b`: 18 models, 1 seed, 126
  pass, 1 warn. Singular tests that read several models have `model` NULL. Pytest coverage
  is in `tests/integration/test_transform.py`
- [x] Fixtures for the data traps, and pytest on the `_test` database. Proof: `make lint test`,
  72 pass. Fixtures come from `tests/fixtures/make_fixtures.py`; minutes are checked against
  hand calculations; the fixture build has exactly 3 warnings (listed in `test_transform.py`).
  Disabling the on-pitch card rule makes 15 tests fail
- [ ] Verification on real data, `docs/source_semantics.md`, module document, SPEC and README

## Known limits and open questions

- The `goals` total printed by `goallens load` would include shootout goals. This season has none.
- One pipeline run across all Airflow tasks: to be decided in M5.

## Check the state

```bash
make up migrate test
git log --oneline -10
```
