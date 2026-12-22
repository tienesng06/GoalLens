# GoalLens

A football data platform on PostgreSQL. It ingests StatsBomb open event data, models it into a
tested warehouse, and uses that warehouse for an expected goals (xG) model and a dashboard.

**Status:** Milestone 1 of 6. Premier League 2015/16 is extracted and loaded into the raw layer
(380 matches, 1.31 M events); dbt staging and core models are next. See [SPEC.md](SPEC.md) for the
full design and roadmap.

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

## Documentation

- [SPEC.md](SPEC.md): design, data model and milestones
- [docs/modules](docs/modules/README.md): how and why each module is built (in Vietnamese)

## Data

Data: [StatsBomb Open Data](https://github.com/statsbomb/open-data). Source files are downloaded at
a pinned commit and are not redistributed in this repository.
