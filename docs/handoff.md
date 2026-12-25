# Handoff

Current state of the project for a new session. Rules for this file are in
[CLAUDE.md](../CLAUDE.md#handoff-file).

**Last updated:** 2026-12-26, UI approved, history cleaned and moved to this repository

## Milestones

| Milestone | State | Evidence and explanation |
|---|---|---|
| M0 Foundation | Done | [00_foundation.md](modules/00_foundation.md), commit `81acede` |
| M1 Extract and raw layer | Done, reviewed | [01_extract_raw.md](modules/01_extract_raw.md), commit `2082886`: 49 tests; 380 matches, 1,313,773 events, 9,908 shots; 988 shot goals + 38 own goals = 1,026 |
| M2 Staging and core | Done, reviewed | [02_staging_core.md](modules/02_staging_core.md), plan [plans/m2.md](plans/m2.md). `make lint test`: 72 tests. `make transform` on PL 2015/16: 145 pass, 1 warn (the off-pitch corner goal); 760/760 scores reconcile; PL `full` |
| M3 Marts and dashboard v1 | Done, reviewed | [03_marts_dashboard.md](modules/03_marts_dashboard.md), plan [plans/m3.md](plans/m3.md). `make lint test`: 129 tests. `make transform` on PL 2015/16: 214 pass, 1 warn (the same off-pitch goal); 20/20 clubs match the official table |
| M4 Features, models, scoring | Done, reviewed at 1e65bc4 | [04_features_model.md](modules/04_features_model.md), plan [plans/m4.md](plans/m4.md), [evaluation.md](../reports/evaluation.md). `make lint test`: 210 tests. `make pipeline` on PL 2015/16: transform 171 pass, 1 warn; 9,908 shots scored; marts 69 pass. `logreg-7a06c100e7bb` is active: test log loss 0.2807, baseline 0.3271, StatsBomb 0.2688 |
| M5 Orchestration, leagues, scale | Done, reviewed and approved at `a5fe1d8` | [05_airflow_leagues.md](modules/05_airflow_leagues.md), plan [plans/m5.md](plans/m5.md). `make lint test`: 248 tests; `make test-dags`: 4. Five leagues: transform 178 pass, 2 warn; marts 73 pass. Every table has the same checksum after `make pipeline` and after the DAG. No incremental model: `fact_events` takes 23–37 s, the threshold was 60 s |
| M6 Delivery | Done, reviewed at `5c9fdab` | [06_delivery.md](modules/06_delivery.md), plan [plans/m6.md](plans/m6.md). `make lint test`: 264 tests; `make test-dags`: 4. The README followed in a fresh clone gives the same counts, model version and test log loss. No secret in the history. [Release `v1.0`](https://github.com/tienesng06/goallens/releases/tag/v1.0) points to `5c9fdab` and holds the dbt docs |

## In progress

UI changes, following the approved plan [plans/ui.md](plans/ui.md) (source:
[feedback_UI.md](feedback_UI.md); the plan wins where they differ). All three parts are done and approved at `36fe08c`.
The only open work is the move to a public repository, see Next.
Explanation: [07_dashboard_ui.md](modules/07_dashboard_ui.md).

| Part | State |
|---|---|
| UI-A Foundation: English, menu, pickers, links, names, colours | Done, reviewed at `931f8e6`. `make lint test`: 297 tests. All 4,267 views (every league, club, player and match) show the same numbers as `b95a5cd`; the old columns of all nine marts have the same checksums |
| UI-B The five football pages | Done, reviewed at `e0b03cd`. `make lint test`: 376 tests. At 1440 pixels every table of the five pages shows all its columns for all five leagues. No number changed, only minutes are written as in football (`66'`, `90+5'`). `mart_match_summary` has one new column, `own_goal_times_for`. `assert_scorers_match_score`: scorers and own goals add up to the score in all 1,551 matches |
| UI-C Technical pages, phone, documents | Done, reviewed at `d724220`. `make lint test`: 429 tests, 8 of them added after the review. The conclusions of xG model come from the registry, the status line of Data quality from `meta.dq_results`. At 390 pixels: points in sight on Leagues, no sideways scroll on Home, three numbers in a row, the same part of the pitch at every width; at 1440 no column is cut. All 4,267 views show the same numbers as `e0b03cd`, and the marts have the same checksums. 57 injected bugs each turned a test red. The README was followed in a fresh clone up to `make pipeline`, without training |

## Next

1. Finish [plans/public.md](plans/public.md). The history is cleaned; the plan lists what is left: the push, the
   release `v1.0`, CI and the reviewer's scan. Then the owner makes this repository public.
   Never push the old local folder or the old repository `goallens-private` here: they hold the history before cleaning.

## Data on the main database

Premier League, La Liga, Serie A (380 matches each) and Ligue 1 (377) are
`full`; the Bundesliga (34) is `single_club`. 5,436,699 events, 38,728 shots, database 6.5 GB, `data/`
4.4 GB. Set `SCOPE=2:27,11:27,12:27,7:27,9:27` in `.env` to get the same.

The two warnings are accepted. `assert_matches_not_below_expected`: Ligue 1 lacks 3 matches (seed
`missing_matches`), the Bundesliga has one club only. `fact_shots_location_in_pitch`: two shots
at x = 120.2, one in the Premier League (known since M2) and one in the Bundesliga; dbt prints 1
because it counts distinct wrong values. Both are in `core.flagged_events`.

## Known limits and open questions

- AppTest cannot click a table cell or press Back: after changing `app/components/choices.py`, `show_table`
  or the Streamlit version, try both in a browser, and open a link in a new window.
- After opening a page from the menu, Back needs two presses: Streamlit first adds the bare address.
- With "All clubs", typing two team names finds no match. Choose one club, then type the other.
- Making the repository public is the owner's decision. Its history was rewritten on 2026-12-26 to remove the author's
  personal email and two Claude session links, so every commit has a new hash. The documents use the new hashes; the
  old ones exist only in `goallens-private`. Commit with the GitHub noreply address.
- The model registry of a database filled before that date still names the code by its old hash (`evaluation.md` shows
  the new one). Evaluating again there would write the old hash back into the report.
- The tag `v1.0` stays at `5c9fdab`; later commits do not move it.
- The PL 2015/16 test matches were opened once, for `logreg-7a06c100e7bb`. A later model needs other
  test matches (M5 adds leagues); `--reopen-test` is the owner's decision.
- `assist_type` was kept by a narrow margin: 8 of 200 other bootstrap seeds would have rejected it.
- Artifacts are not in git. On a new machine `make train` gives the same version; with an empty
  registry it must also be evaluated before it can be activated. Repeating the evaluation of that same
  version chooses nothing, so it does not spend the test set.
- On Linux x86 the reviewer trained the model from scratch and reports the same version, test log loss 0.28068 and a
  Premier League xG total of 949.82. That compares results, not the artifact byte by byte.
- The model has never been measured on La Liga, Serie A, Ligue 1 or the Bundesliga, so that they can
  still serve as test matches. Goals − xG there may be the model's error; decide nothing from it (M5
  doc, section 4).
- Airflow runs the image of the last `make airflow-up`, not the working directory. No automatic test
  checks that tasks cannot write to its code (`tar.umask` in the Makefile).
- The `goals` total printed by `goallens load` includes shootout goals. PL 2015/16 has none.
- `dbt build` replaces a core table before its tests run; a failing test skips downstream models
  but does not restore the old table (M2 doc, section 3).
- `make test` and `make transform` at the same time in one checkout share `dbt/goallens/target/`.
- `assert_full_teams_play_eleven_times_duration` covers 599 of 760 team-matches; the 161 with a dismissal or a Player
  Off rely on the other minutes tests.
- `follow_browser` is JavaScript, and no automatic test runs it. CI checks that every page mounts it,
  that both themes give the same numbers, and that charts use only their theme's colours. After changing
  it or upgrading Streamlit, switch the theme and the width in a browser and check that the page follows and
  does not keep rerunning. On a phone the first run is that of a wide screen, and a second one follows.
- Streamlit remembers a theme chosen in the menu per page address; another page opened by its address follows the system.
- The dashboard asks for a transform after every successful load newer than the build, even one that loaded nothing.
- The images in `docs/img` and the numbers in the article are copies. After a change of model or data, run the
  article's SQL and `scripts/leicester_figures.py` again and retake the screenshots.
- Streamlit fits a table column to its first rows, so `show_table` sets the width of name columns itself. A
  click on the "Min" header sorts it as text (`10'` before `2'`). After changing columns or a layout, compare
  `scrollWidth` with `clientWidth` of `.dvn-scroller` in a browser: no automatic test measures text.
- At 390 pixels the full league table and the wider tables of the other pages scroll inside their frame; Home and
  the short league table do not. At 360 pixels they do, by up to 30 pixels. On a phone the
  buttons over tables and charts are hidden (search, download, full screen), because they cover the heading above.
- When a build failed or the marts are old, Data quality says so twice: the message every page has, and its own
  status line.
- The colours of chosen buttons in `page_style` rely on attributes inside Streamlit's HTML (`data-selected`).
  After upgrading Streamlit, choose a situation on Matches in both themes and look at the label.
- No loaded season is `sparse`: that path is tested on synthetic data only.
- The season pickers open on La Liga: full seasons come first, then by name.

## Check the state

```bash
make up migrate test
make pipeline
make app
git log --oneline -10
```
