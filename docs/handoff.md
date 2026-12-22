# Handoff

Current state of the project for a new session. Rules for this file are in
[CLAUDE.md](../CLAUDE.md#handoff-file).

**Last updated:** 2026-12-22, step 0 of M2 done; no dbt code yet

## Milestones

| Milestone | State | Evidence and explanation |
|---|---|---|
| M0 Foundation | Done | [00_foundation.md](modules/00_foundation.md), commit `46b0cc8` |
| M1 Extract and raw layer | Done, reviewed | [01_extract_raw.md](modules/01_extract_raw.md), commit `6eb1b03`: 49 tests; 380 matches, 1,313,773 events, 9,908 shots; 988 shot goals + 38 own goals = 1,026 |
| M2 Staging and core | Plan approved, in progress | Below |
| M3 to M6 | Not started | SPEC §15 |

## In progress: M2

### Tasks

- [x] Step 0, own commit: load stats counted rolled-back work. `_Run.transaction()` adds
  `files_registered`, `rejected` and `drift` only after the commit. Proof:
  `test_stats_count_only_committed_work` (fails on `69a2dff`, passes now; 50 tests)
- [ ] dbt project, sources, seed, dependency group (`default-groups` must keep `dev`)
- [ ] Staging models
- [ ] Core models, `minutes_played`, `coverage_class`
- [ ] dbt tests, including score reconciliation per match and team
- [ ] `meta.dq_results` and `goallens transform`
- [ ] Fixtures for the data traps, and pytest on the `_test` database
- [ ] Verification on real data, `docs/source_semantics.md`, module document, SPEC and README

### Decisions

- `minutes_played` is actual time on the pitch, including stoppage time. There is no column capped
  at 90. It comes from events (Starting XI, substitutions, Player Off/On, dismissals, Half End), not
  from lineup positions.
- `is_starter` comes from the `Starting XI` event. Lineups show no starters for Swansea City in
  match 3754047.
- A dismissal ends playing time only if the player is on the pitch at that moment.
- Out-of-range locations are flagged, not removed: shot `538f0ed8-576f-420c-adab-09e8c97c34b4` at
  [120.2, 1.0] is a real goal. `has_valid_location` is never NULL in `fact_shots`. The listing
  model is `flagged_events`.
- `coverage_class` also has `not_loaded`, for seasons with no loaded matches.
- `stg_player_positions` and `stg_passes` are not built in M2; nothing uses them yet.
- `dq_results.run_id` is the latest load. `transform` takes the same advisory lock as `load`.
- dbt usage statistics are disabled.

### Expected on Premier League 2015/16

`fact_events` 1,313,773. `fact_shots` 9,908, of which 988 goals and 91 penalties. `fact_own_goals`
38. `fact_player_appearances` 13,678 rows, of which 10,469 appeared and 8,360 started. No score
mismatch in 760 team-matches. Coverage class `full`.

## Known limits and open questions

- `dbt build` replaces a core table before its tests run, so a failed test blocks later steps but
  does not restore the previous table.
- The `goals` total printed by `goallens load` would include shootout goals. This season has none.
- One pipeline run across all Airflow tasks: to be decided in M5.

## Check the state

```bash
make up migrate test
git log --oneline -10
```
