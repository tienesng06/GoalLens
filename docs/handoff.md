# Handoff

Current state of the project for a new session. Rules for this file are in
[CLAUDE.md](../CLAUDE.md#handoff-file).

**Last updated:** 2026-12-23, review of 85490d9 fixed, before A6

## Milestones

| Milestone | State | Evidence and explanation |
|---|---|---|
| M0 Foundation | Done | [00_foundation.md](modules/00_foundation.md), commit `46b0cc8` |
| M1 Extract and raw layer | Done, reviewed | [01_extract_raw.md](modules/01_extract_raw.md), commit `6eb1b03`: 49 tests; 380 matches, 1,313,773 events, 9,908 shots; 988 shot goals + 38 own goals = 1,026 |
| M2 Staging and core | Done, reviewed | [02_staging_core.md](modules/02_staging_core.md), plan [plans/m2.md](plans/m2.md). `make lint test`: 72 tests. `make transform` on PL 2015/16: 145 pass, 1 warn (the off-pitch corner goal); 760/760 scores reconcile; PL `full` |
| M3 Marts and dashboard v1 | Done, reviewed | [03_marts_dashboard.md](modules/03_marts_dashboard.md), plan [plans/m3.md](plans/m3.md). `make lint test`: 129 tests. `make transform` on PL 2015/16: 214 pass, 1 warn (the same off-pitch goal); 20/20 clubs match the official table |
| M4 Features, models, scoring | Done, reviewed at fbcaaf9 | [04_features_model.md](modules/04_features_model.md), plan [plans/m4.md](plans/m4.md), [evaluation.md](../reports/evaluation.md). `make lint test`: 210 tests. `make pipeline` on PL 2015/16: transform 171 pass, 1 warn; 9,908 shots scored; marts 69 pass. `logreg-7a06c100e7bb` is active: test log loss 0.2807, baseline 0.3271, StatsBomb 0.2688 |
| M5 Orchestration, leagues, scale | In progress | Plan [plans/m5.md](plans/m5.md) |
| M6 | Not started | SPEC §15 |

## In progress

M5, by the approved [plan](plans/m5.md). Order: A1–A5, B1, A6, B2, then report and wait for the
owner before part C.

| Task | State |
|---|---|
| A1 Plan saved | Done |
| A2 `TRAIN_SCOPE` | Done |
| A3 Ranking rule per league | Done |
| A4 Official tables and missing matches | Done |
| A5 Dashboard for several leagues | Done |
| B1 `shm_size`, Premier League snapshot, first measurement | Done: 236 tests |
| Review of `85490d9` | Fixed: order of pitch changes, tests for 7 missed mistakes, "1. Bundesliga" shown as a list. 245 tests |
| A6 Load the other leagues | Next, when the owner says so. Expected numbers: plan, section 8 |

B1 on PL 2015/16, median of 3 runs: extract 0.3 s, load 2.5 s, transform 13.1 s, score 1.9 s,
marts 3.5 s; `fact_events` 6.0 s (46% of transform, limit 60 s and 1/3). Shared memory peaked at
6 MB of 256 MB; the database is 1,578 MB. Every Premier League row in the marts, the model input and
the core tables compared is the same as before M5. Seeds are now rebuilt on every run
(`+full_refresh`): without it a new seed column broke `make transform` on an existing database.

A6 needs about 25 GB free and the owner's word that the clean-up is finished. "Adding a league is
configuration only" was not met at the first try: La Liga match 3825739 needed a fix in
`int_pitch_changes.sql` ([M2 doc](modules/02_staging_core.md)). The M5 module document must say so.

## Known limits and open questions

- The PL 2015/16 test matches were opened once, for `logreg-7a06c100e7bb`. A later model needs other
  test matches (M5 adds leagues); `--reopen-test` is the owner's decision.
- `assist_type` was kept by a narrow margin: 8 of 200 other bootstrap seeds would have rejected it.
- Artifacts are not in git. On a new machine `make train` gives the same version; with an empty
  registry it must also be evaluated before it can be activated. Repeating the evaluation of that same
  version chooses nothing, so it does not spend the test set.
- Reproducing the model on another CPU is tested by simulation only.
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
- The dashboard warns that a transform is due after every successful load that is newer than the
  build, even one that loaded nothing new.
- The scatter labels on League Analysis can overlap where clubs are close (Crystal Palace and
  Watford); the table below the charts has the values.
- No loaded season is `single_club` or `sparse`: those paths are tested on synthetic data only.

## Check the state

```bash
make up migrate test
make pipeline
make app
git log --oneline -10
```
