# GoalLens

A football data platform on PostgreSQL. It ingests StatsBomb open event data, models it into a
tested warehouse, and uses that warehouse for an expected goals (xG) model and a dashboard.

**Status:** Milestone 5 of 6 complete. Five 2015/16 leagues (1,551 matches, 5.44 M events, 38,728
shots) load from one setting, are modelled with dbt into tested staging, core and mart layers, scored
by GoalLens' own xG model, and shown in a seven-page dashboard. The pipeline runs with Make or with
Airflow. The computed tables of the Premier League, La Liga and Serie A match the official ones, and
so does Ligue 1 once the three matches the source lacks are added. The Bundesliga has one club's
matches only. See [SPEC.md](SPEC.md) for the full design and roadmap.

The model is a logistic regression, measured once on the last 57 matches of the season. It is clearly
better than a constant goal rate and not as good as StatsBomb's own xG:

| Test set, 1,551 shots | Log loss | Brier | ROC-AUC |
|---|---|---|---|
| Baseline (goal rate) | 0.327 | 0.091 | 0.500 |
| GoalLens model | 0.281 | 0.080 | 0.767 |
| StatsBomb xG | 0.269 | 0.076 | 0.788 |

Confidence intervals, reliability and error analysis: [reports/evaluation.md](reports/evaluation.md).

![League Analysis page: league table next to the ranking by xG difference](docs/modules/img/m4_league_analysis.png)

## Setup

Requires [uv](https://docs.astral.sh/uv/), Docker with Compose, and Make.

```bash
make setup     # install dependencies and git hooks, create .env
make up        # start PostgreSQL
make migrate   # create the database schemas
make test      # run all tests
```

`make setup` creates `.env` from `.env.example`. Change the password there before the first
`make up`. If port 5432 is in use, change `POSTGRES_PORT`. Run `make` to list all commands.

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
make transform  # dbt build of staging and core with their tests (~25 s)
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

Without an active model the marts use StatsBomb's xG.

```bash
make train                                   # register a model, inactive; prints its version
uv run goallens model evaluate <version>     # measure it on the test matches, write reports/evaluation.md
uv run goallens model activate <version>
make score marts                             # use it
```

The model learns from `TRAIN_SCOPE`, whatever else `SCOPE` loads. The same data, parameters and
packages give the same version, so `make train` on a fresh clone gives the model described above; its
artifact is not in the repository. `evaluate` refuses a second version on test matches that were
already used, and code with uncommitted changes. `uv run goallens model experiment` tries optional
features on the validation matches only.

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

Pages: Overview, Match Explorer, Player Analysis, Club Analysis, League Analysis, Model
Evaluation and Data Quality. The interface is in Vietnamese. It reads the marts and
the model registry, refreshes after every command that changes them, and warns when the latest build
failed, when the marts are out of date, or when they do not use the active model.

## Documentation

- [SPEC.md](SPEC.md): design, data model and milestones
- [docs/source_semantics.md](docs/source_semantics.md): how to read the source data, and its traps
- [docs/modules](docs/modules/README.md): how and why each module is built (in Vietnamese)

## Data

Data: [StatsBomb Open Data](https://github.com/statsbomb/open-data). Source files are downloaded at
a pinned commit and are not redistributed in this repository.
