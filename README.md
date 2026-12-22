# GoalLens

A football data platform on PostgreSQL. It ingests StatsBomb open event data, models it into a
tested warehouse, and uses that warehouse for an expected goals (xG) model and a dashboard.

**Status:** Milestone 3 of 6. Premier League 2015/16 (380 matches, 1.31 M events, 9,908 shots) is
loaded, modelled with dbt into tested staging, core and mart layers, and shown in a six-page
dashboard. The computed league table matches the official one. The xG shown is StatsBomb's own;
GoalLens' model is next. See [SPEC.md](SPEC.md) for the full design and roadmap.

![League Analysis page: league table next to the ranking by xG difference](docs/modules/img/m3_league_analysis.png)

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

Both are incremental: a second run downloads and loads nothing. `uv run goallens extract --full`
refetches every match after changing `STATSBOMB_COMMIT_SHA`. `uv run goallens known-keys` rebuilds
the list of known JSON key paths used for schema-drift detection. Each load is recorded in
`meta.pipeline_runs`; rejected records and drift go to `meta.rejected_records` and
`meta.schema_drift`.

## Build and test the warehouse

```bash
make transform  # dbt build of staging and core with their tests (~25 s)
make marts      # dbt build of the marts with theirs (~4 s)
make dbt-docs   # generate the dbt docs and serve the lineage on http://localhost:8080
```

Both record every result in `meta.dq_results` and exit non-zero if an error-level test fails;
warnings do not stop them. `make marts` refuses to run on a failed transform. To run dbt by hand:
`cd dbt/goallens && uv run --env-file ../../.env dbt build --profiles-dir .`. `make test` also runs the dbt build, on
synthetic fixtures in the throwaway `<db>_test` database.

After pulling a change that adds a migration, run `make migrate` before `make transform`.

## Dashboard

```bash
make app        # http://localhost:8501, reachable from this machine only
```

Pages: Overview, Match Explorer, Player Analysis, Club Analysis, League Analysis and Data Quality.
The interface is in Vietnamese. It reads the marts, refreshes after every load or transform, and
warns when the latest build failed or is older than the latest load.

## Documentation

- [SPEC.md](SPEC.md): design, data model and milestones
- [docs/source_semantics.md](docs/source_semantics.md): how to read the source data, and its traps
- [docs/modules](docs/modules/README.md): how and why each module is built (in Vietnamese)

## Data

Data: [StatsBomb Open Data](https://github.com/statsbomb/open-data). Source files are downloaded at
a pinned commit and are not redistributed in this repository.
