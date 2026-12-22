# Handoff

Current state of the project for a new session. Rules for this file are in
[CLAUDE.md](../CLAUDE.md#handoff-file).

**Last updated:** 2026-12-22, M2 reviewed at `f6a199b`; M3 plan approved

## Milestones

| Milestone | State | Evidence and explanation |
|---|---|---|
| M0 Foundation | Done | [00_foundation.md](modules/00_foundation.md), commit `46b0cc8` |
| M1 Extract and raw layer | Done, reviewed | [01_extract_raw.md](modules/01_extract_raw.md), commit `6eb1b03`: 49 tests; 380 matches, 1,313,773 events, 9,908 shots; 988 shot goals + 38 own goals = 1,026 |
| M2 Staging and core | Done, reviewed | [02_staging_core.md](modules/02_staging_core.md), plan [plans/m2.md](plans/m2.md). `make lint test`: 72 tests. `make transform` on PL 2015/16: 145 pass, 1 warn (the off-pitch corner goal); 760/760 scores reconcile; PL `full` |
| M3 Marts and dashboard v1 | In progress | Plan: [plans/m3.md](plans/m3.md) |
| M4 to M6 | Not started | SPEC §15 |

## In progress

M3, in the order of [plans/m3.md](plans/m3.md) section 10. Done: steps 1-6 (review items, the 8
marts, the repository; `make lint test` and `make transform` pass, the PL 2015/16 table matches the official one).
Next: step 7 (dashboard frame, then the pages).

## Known limits and open questions

- The `goals` total printed by `goallens load` includes shootout goals. PL 2015/16 has none.
- `dbt build` replaces a core table before its tests run; a failing test skips downstream models
  but does not restore the old table (M2 doc, section 3).
- `transform.py` finds the dbt project relative to the source checkout; M5 must set it for the
  Airflow image (`shortcut:` comment).
- Running `make test` and `make transform` at the same time in one checkout shares
  `dbt/goallens/target/`; the reviewer uses its own clone.
- `assert_full_teams_play_eleven_times_duration` covers 599 of 760 team-matches. The 161 with a
  dismissal or a Player Off rely on the other minutes tests and the hand calculations.
- SPEC §3.2 is not met until the owner supplies the StatsBomb logo (the media pack cannot be
  downloaded by script). Do not take it from anywhere else.
- `mart_league_table` ranks by points, goal difference, goals scored: the Premier League rule. Check
  each league's own rule in M5 before comparing with its official table (La Liga and Serie A may use
  head-to-head).
- One pipeline run across all Airflow tasks: to be decided in M5.

## Check the state

```bash
make up migrate test
make transform
git log --oneline -10
```
