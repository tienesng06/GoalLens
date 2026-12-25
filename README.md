<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="app/assets/goallens_logo_dark.png">
    <img src="app/assets/goallens_logo_light.png" alt="GoalLens" width="260">
  </picture>
</p>

# GoalLens

A football data platform on PostgreSQL. It ingests StatsBomb open event data, models it into a
tested warehouse, and uses that warehouse for an expected goals (xG) model and a dashboard.

- **Data:** five 2015/16 leagues load from one setting: 1,551 matches, 5.44 M events, 38,728 shots.
- **Warehouse:** dbt builds tested staging, core and mart layers. The computed tables of the Premier
  League, La Liga and Serie A match the official ones, and so does Ligue 1 once the three matches the source
  lacks are added.
- **Model:** GoalLens' own xG, a logistic regression, scores every shot in batch.
- **Running it:** with Make, or with Airflow, which calls the same commands.

**Status:** all milestones are built. [SPEC.md](SPEC.md) has the full design.

![Leagues page: the Premier League table with the rank by xG difference](docs/img/league_analysis.png)

*Leagues, with xG from the GoalLens model. Before a model is trained, the same page shows StatsBomb's xG
and other values in the xG columns.*

The model was measured once, on the last 57 matches of the season. It is clearly better than a constant goal
rate and not as good as StatsBomb's own xG:

| Test set, 1,551 shots | Log loss | Brier | ROC-AUC |
|---|---|---|---|
| Baseline (goal rate) | 0.327 | 0.091 | 0.500 |
| GoalLens model | 0.281 | 0.080 | 0.767 |
| StatsBomb xG | 0.269 | 0.076 | 0.788 |

Confidence intervals, reliability and error analysis: [reports/evaluation.md](reports/evaluation.md).

What the data can answer: [Leicester City 2015/16: chance quality or
overperformance?](docs/articles/leicester_2015_16.md)

## Architecture

```mermaid
flowchart TD
    source["StatsBomb open data<br>at a pinned commit"] -->|"extract (Python)"| landing["data/landing<br>JSON files"]
    landing -->|"load (Python)"| raw
    subgraph pg [PostgreSQL]
        raw["raw<br>one row per event, JSONB"] -->|"transform (dbt)"| core["staging, core, features<br>tested tables"]
        core -->|"score (Python)"| ml["ml<br>model registry, shot predictions"]
        core -->|"marts (dbt)"| marts["marts<br>one definition per metric"]
        ml --> marts
        meta["meta<br>runs, rejects, drift, test results"]
    end
    core -->|"train, evaluate, activate (by hand)"| model["models/<br>model file"]
    model --> ml
    marts --> app["Streamlit dashboard"]
    ml --> app
    meta --> app
```

Python and dbt record each run in `meta`. Alembic owns the schemas Python writes, dbt the ones it builds.
Airflow is optional: its tasks call the same `goallens` commands as `make pipeline`. The reasons are in
[docs/decisions](docs/decisions).

![dbt lineage: raw tables on the left, marts on the right](docs/img/lineage.png)

The full dbt docs, with every table, column and test, are one file in the
[release v1.0](https://github.com/tienesng06/goallens/releases/tag/v1.0): download `dbt_docs.html` and open it in a
browser.

## From a clean machine to the dashboard

Requires Git, [uv](https://docs.astral.sh/uv/), Docker with Compose, and Make. uv installs Python 3.12 if it is
missing. The default is one league, the Premier League 2015/16: a download of about 1.1 GB, and about 6 GB of
disk in all, with uv's cache and the PostgreSQL image. On an Apple silicon laptop the commands below took five
minutes, four of them for `make pipeline`; the download depends on your connection. Use `git clone` and not the ZIP file, because `evaluate` records the commit of the code.

```bash
git clone https://github.com/tienesng06/goallens.git && cd goallens
make setup        # install dependencies and git hooks, create .env
```

Now change `POSTGRES_PASSWORD` in `.env`, before the database is created. Then:

```bash
make up migrate   # start PostgreSQL, create the schemas
make pipeline     # download, load, build and test everything
make app          # open http://localhost:8501
```

The dashboard now works, with **StatsBomb's xG**, which it labels "xG (StatsBomb, temporary)". The GoalLens
model is not in the repository. To use it, train it:

```bash
make train        # prints the version
uv run goallens model evaluate logreg-7a06c100e7bb
uv run goallens model activate logreg-7a06c100e7bb
make score marts
```

The same data and packages give the same version. If `make train` prints another name, use that one in the two
commands. `evaluate` writes `reports/evaluation.md` again with
your date and commit, so `git status` shows it as changed; `git restore reports/evaluation.md` brings the original
back.

`make test` runs all tests in about three and a half minutes, in a throwaway `<db>_test` database. Run `make` to list all commands.

**If something is in the way**

- *Password changed after the first `make up`.* The database keeps the old one, and every command fails with
  "password authentication failed". Set the new password there too, by typing it twice:
  `docker compose exec db psql -U goallens -d goallens -c '\password'`
  If it still fails, your terminal holds the old value in a variable, which wins over `.env`: run
  `unset POSTGRES_PASSWORD` or open a new terminal. If a new terminal has it too, quit your editor completely and
  open it again.
- *Port 5432 is in use.* Change `POSTGRES_PORT` in `.env` and run `make up` again.
- *Port 8501 is in use.* Run `uv run streamlit run app/streamlit_app.py --server.port 8502`.
- *You want the disk back.* `docker compose --profile airflow down --volumes` deletes the databases for good; then
  delete the folder. The Docker images and uv's cache are still there. `docker image rm postgres:16` removes the
  first, and `docker image rm goallens-airflow` the second if you built it. `uv cache clean` empties the cache for
  all your projects, which then download their packages again.

## Load the data

```bash
make extract   # download the files in SCOPE at the pinned commit (~1.1 GB, ~1.5 min)
make load      # load them into the raw layer (~1.5 min the first time)
```

`SCOPE` in `.env` is the Premier League by default. For all five leagues set
`SCOPE=2:27,11:27,12:27,7:27,9:27`: 3.6 GB more to download, a 6.5 GB database, about 10 minutes.

Both are incremental: a second run downloads and loads nothing. `uv run goallens extract --full`
refetches every match after changing `STATSBOMB_COMMIT_SHA`. `uv run goallens known-keys` rebuilds
the list of known JSON key paths used for schema-drift detection. Each load is recorded in
`meta.pipeline_runs`; rejected records and drift go to `meta.rejected_records` and
`meta.schema_drift`.

## Build and test the warehouse

```bash
make transform  # dbt build of staging and core with their tests (~30 s)
make score      # xG of every shot from the active model, if there is one (~3 s)
make marts      # dbt build of the marts with their tests (~5 s)
make pipeline   # extract, load, transform, score and marts, stopping at the first failure
make dbt-docs   # generate the dbt docs and serve the lineage on http://localhost:8080
```

`transform` and `marts` record every result in `meta.dq_results` and exit non-zero if an error-level
test fails; warnings do not stop them. `score` and `marts` refuse to run on a failed transform, and
`marts` also when the active model has not scored the latest one. dbt run by hand skips these checks
and records nothing, so use it only to work on single models:
`cd dbt/goallens && uv run --env-file ../../.env dbt build --profiles-dir . --select <model>`.
`make test` also runs the dbt builds, on synthetic fixtures in the throwaway `<db>_test` database.

After pulling a change that adds a migration, run `make migrate` before `make transform`.

## Train a model

The commands are [above](#from-a-clean-machine-to-the-dashboard). Without an active model the marts use
StatsBomb's xG.

The model learns from `TRAIN_SCOPE`, whatever else `SCOPE` loads. `evaluate` measures it on the test matches. It
refuses a second version on test matches that were already used, and code with uncommitted changes.
`uv run goallens model experiment` tries optional features on the validation matches only.

## Run it with Airflow (optional)

```bash
make airflow-up    # build the image from the last commit, start Airflow on http://localhost:8081
make test-dags     # check the DAGs with a real Airflow; needs no database
make airflow-down  # stop Airflow only
```

Run `make migrate` first. The user is `admin`; `docker compose logs airflow-apiserver | grep Password`
shows the generated password. Trigger `goallens_pipeline` on the page: it runs the same five commands
as `make pipeline`, for the same `SCOPE`, and gives the same tables. Nothing is scheduled, because the
source commit is pinned. `goallens_train` registers a model, inactive; evaluating and activating it stay
manual, outside Airflow.

- The first `make airflow-up` writes three generated secrets to `.env`. The page is reachable from this
  machine only.
- The image (2.4 GB) holds committed code only. After a commit or a change in `.env`, run
  `make airflow-up` again.
- Airflow reads and writes `./data` and `./models`, whatever `DATA_ROOT` and `MODEL_DIR` say.
- On Linux, add `AIRFLOW_UID=<output of id -u>` to `.env` first, so that it can write to them.

## Dashboard

```bash
make app        # http://localhost:8501, reachable from this machine only
```

The menu has five football pages and two about the data:

| Page | Shows |
|---|---|
| Home | Top scorers, best xG difference and biggest wins of a league, and what is loaded |
| Leagues | League table next to the rank by xG difference, goals against xG, the leagues side by side |
| Clubs | Position, results, attack and defence against xG, shot maps |
| Players | Goals and xG, shot map, figures per 90 minutes |
| Matches | Score and scorers, the teams side by side, biggest chances, shot map |
| xG model | Three conclusions about the model, then the test results behind them |
| Data quality | One line that says whether the data is all right, then loads, checks and warnings |

A choice of league, club, player or match stays when you change page, and is part of the address, so a link opens the
same page. Click a green name, date or score in a table to open its page. Names are found with or without accents.

The dashboard reads the marts and the model registry, refreshes after every command that changes them, and warns when the
latest build failed, when the marts are out of date, or when they do not use the active model. It follows the system's
light or dark theme; the menu at the top right can override that. The pages also fit the width of a phone.

![Clubs page in the dark theme: Leicester City, first with 81 points, xG difference +17.3](docs/img/club_analysis_dark.png)

*Clubs: Leicester City, with xG from the GoalLens model.*

![xG model page: three conclusions, the test metrics and the reliability charts](docs/img/model_evaluation.png)

*xG model: the GoalLens model next to the baseline and StatsBomb's xG, on the test matches.*

## Limitations

- The model learned from one season of one league. It has never been measured on La Liga, Serie A, Ligue 1 or the
  Bundesliga, on purpose, so that they can still serve as test matches. Goals minus xG there may be the model's
  error.
- About 70% of the Premier League shots it scores are shots it learned from. Season totals look closer to the goals
  than they would on new matches.
- It does not know where the goalkeeper and the defenders stood. The data has this; the model does not use it yet.
- The Bundesliga has the 34 matches of one club, so it has no league table. Ligue 1 lacks three matches, which are
  named on the dashboard.
- Everything is from 2015/16, and the source is pinned to one commit. This is not a live service.

## Next steps

1. Positions of the goalkeeper and defenders at the shot, as model features.
2. A gradient boosting model as challenger, tuned on validation matches only.
3. Expected points, simulated from the xG of each shot.
4. World Cup and Euro tournaments with complete data.
5. A containerised deployment of the dashboard.

The full list is in [SPEC §17](SPEC.md#17-future-extensions-only-after-m6).

## Documentation

- [SPEC.md](SPEC.md): design, data model and milestones
- [docs/decisions](docs/decisions): nine decisions, each with its context and its price
- [docs/articles](docs/articles/leicester_2015_16.md): Leicester City 2015/16, with the SQL behind every number
- [docs/source_semantics.md](docs/source_semantics.md): how to read the source data, and its traps
- [docs/modules](docs/modules/README.md): how and why each module is built (in Vietnamese)

## Data

<a href="https://github.com/statsbomb/open-data"><img src="app/assets/statsbomb_logo.png" alt="StatsBomb" width="200"></a>

Data: [StatsBomb Open Data](https://github.com/statsbomb/open-data). Using it means accepting the StatsBomb Public
Data User Agreement (`LICENSE.pdf` in that repository). What matters most here:

- The data may not be passed on (1.2.1). Source files are downloaded at a pinned commit and are not in this
  repository; the test fixtures are synthetic.
- Neither the data nor analysis made from it may be used commercially (1.2.2).
- Published analysis must show the StatsBomb logo (1.4).

The official league tables used as a check
([official_league_tables.csv](dbt/goallens/seeds/official_league_tables.csv)) and the scores of the three Ligue 1
matches the source lacks ([missing_matches.csv](dbt/goallens/seeds/missing_matches.csv)) come from Wikipedia, under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The exact revisions are in
[scripts/fetch_official_table.py](scripts/fetch_official_table.py).

## License

[MIT](LICENSE), for the code only. It does not cover the two logos, the numbers and figures derived from StatsBomb
data (`reports/`, the screenshots, the article), or the tables and scores from Wikipedia.
