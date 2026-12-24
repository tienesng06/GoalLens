# Handoff

Current state of the project for a new session. Rules for this file are in
[CLAUDE.md](../CLAUDE.md#handoff-file).

**Last updated:** 2026-12-23, M6 part C finished, waiting for review

## Milestones

| Milestone | State | Evidence and explanation |
|---|---|---|
| M0 Foundation | Done | [00_foundation.md](modules/00_foundation.md), commit `46b0cc8` |
| M1 Extract and raw layer | Done, reviewed | [01_extract_raw.md](modules/01_extract_raw.md), commit `6eb1b03`: 49 tests; 380 matches, 1,313,773 events, 9,908 shots; 988 shot goals + 38 own goals = 1,026 |
| M2 Staging and core | Done, reviewed | [02_staging_core.md](modules/02_staging_core.md), plan [plans/m2.md](plans/m2.md). `make lint test`: 72 tests. `make transform` on PL 2015/16: 145 pass, 1 warn (the off-pitch corner goal); 760/760 scores reconcile; PL `full` |
| M3 Marts and dashboard v1 | Done, reviewed | [03_marts_dashboard.md](modules/03_marts_dashboard.md), plan [plans/m3.md](plans/m3.md). `make lint test`: 129 tests. `make transform` on PL 2015/16: 214 pass, 1 warn (the same off-pitch goal); 20/20 clubs match the official table |
| M4 Features, models, scoring | Done, reviewed at fbcaaf9 | [04_features_model.md](modules/04_features_model.md), plan [plans/m4.md](plans/m4.md), [evaluation.md](../reports/evaluation.md). `make lint test`: 210 tests. `make pipeline` on PL 2015/16: transform 171 pass, 1 warn; 9,908 shots scored; marts 69 pass. `logreg-7a06c100e7bb` is active: test log loss 0.2807, baseline 0.3271, StatsBomb 0.2688 |
| M5 Orchestration, leagues, scale | Done, reviewed and approved at `2e8bfea` | [05_airflow_leagues.md](modules/05_airflow_leagues.md), plan [plans/m5.md](plans/m5.md). `make lint test`: 248 tests; `make test-dags`: 4. Five leagues: transform 178 pass, 2 warn; marts 73 pass. Every table has the same checksum after `make pipeline` and after the DAG. No incremental model: `fact_events` takes 23–37 s, the threshold was 60 s |
| M6 Delivery | In progress | plan [plans/m6.md](plans/m6.md), SPEC §15 |

## In progress

M6, [plan](plans/m6.md), approved. Three parts, each reviewed before the next: **A** dashboard, **B**
documents, **C** clean machine and security. Part A is closed at `ca2cfdb`. Part B was
reviewed at `c8a86e2`; its five corrections (`82b7b93`) are reviewed together with
**part C, finished and waiting for review**.

- Part A: both logos, the dark theme (`app/components/theme.py`), the DAG assertion. `make lint` and 264 tests pass, `make test-dags`: 4.
- Part B: README, [LICENSE](../LICENSE), nine [decisions](decisions), the [Leicester article](articles/leicester_2015_16.md)
  with its SQL and figures, images in `docs/img`, [06_delivery.md](modules/06_delivery.md).
- Part C: the README followed in a fresh clone of `82b7b93` gives the expected counts, version and test log loss, 7
  pages without errors before and after the model, and 264 tests. No secret in the history, no exploitable flaw found.
  Times, sizes and the scan are in [06_delivery.md](modules/06_delivery.md), section 4. SPEC §19 is ticked.
- Left for the owner: the release `v1.0` and making the repository public. The history holds the author's email and
  two session links, and stays as it is.
- The dbt docs file is not in git. The commands that make it are in 06_delivery.md, section 3. It is attached to the
  release `v1.0` only after part C is reviewed and the owner agrees.

## Data on the main database

Premier League, La Liga, Serie A (380 matches each) and Ligue 1 (377) are
`full`; the Bundesliga (34) is `single_club`. 5,436,699 events, 38,728 shots, database 6.5 GB, `data/`
4.4 GB. Set `SCOPE=2:27,11:27,12:27,7:27,9:27` in `.env` to get the same.

The two warnings are accepted. `assert_matches_not_below_expected`: Ligue 1 lacks 3 matches (seed
`missing_matches`), the Bundesliga has one club only. `fact_shots_location_in_pitch`: two shots
at x = 120.2, one in the Premier League (known since M2) and one in the Bundesliga; dbt prints 1
because it counts distinct wrong values. Both are in `core.flagged_events`.

## Known limits and open questions

- The PL 2015/16 test matches were opened once, for `logreg-7a06c100e7bb`. A later model needs other
  test matches (M5 adds leagues); `--reopen-test` is the owner's decision.
- `assist_type` was kept by a narrow margin: 8 of 200 other bootstrap seeds would have rejected it.
- Artifacts are not in git. On a new machine `make train` gives the same version; with an empty
  registry it must also be evaluated before it can be activated. Repeating the evaluation of that same
  version chooses nothing, so it does not spend the test set.
- Reproducing the model on another CPU: the reviewer trained it from scratch on Linux x86 and reports the
  same version, test log loss 0.28068 and a Premier League xG total of 949.82. That compares results,
  not the artifact byte by byte.
- The model has never been measured on La Liga, Serie A, Ligue 1 or the Bundesliga, so that they can
  still serve as test matches. Goals − xG there may be the model's error; decide nothing from it (M5
  doc, section 4).
- Airflow runs the image of the last `make airflow-up`, not the working directory. No automatic test
  checks that tasks cannot write to its code (`tar.umask` in the Makefile).
- The `goals` total printed by `goallens load` includes shootout goals. PL 2015/16 has none.
- `dbt build` replaces a core table before its tests run; a failing test skips downstream models
  but does not restore the old table (M2 doc, section 3).
- Running `make test` and `make transform` at the same time in one checkout shares
  `dbt/goallens/target/`; the reviewer uses its own clone.
- `assert_full_teams_play_eleven_times_duration` covers 599 of 760 team-matches. The 161 with a
  dismissal or a Player Off rely on the other minutes tests and the hand calculations.
- `follow_theme` is JavaScript, and no automatic test runs it. CI checks that every page mounts it,
  that both themes give the same numbers, and that charts use only their theme's colours. After changing
  it or upgrading Streamlit, switch the theme in a browser and check that the charts follow and that the
  page does not keep rerunning.
- Streamlit remembers a theme chosen in the menu per page address, so opening another page by its address
  follows the system again.
- The dashboard warns that a transform is due after every successful load that is newer than the
  build, even one that loaded nothing new.
- The images in `docs/img` and the numbers in the article are copies. After a change of model or data, run the
  article's SQL and `scripts/leicester_figures.py` again and retake the screenshots.
- The scatter labels on League Analysis can overlap where clubs are close (most of the
  middle of Ligue 1); the table below the charts has the values.
- No loaded season is `sparse`: that path is tested on synthetic data only.
- The season pickers open on La Liga: full seasons come first, then by name.

## Check the state

```bash
make up migrate test
make pipeline
make app
git log --oneline -10
```
