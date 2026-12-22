# GoalLens

A football data platform on PostgreSQL. It ingests StatsBomb open event data, models it into a
tested warehouse, and uses that warehouse for an expected goals (xG) model and a dashboard.

**Status:** Milestone 0 of 6. The foundation works; ingestion is next. See [SPEC.md](SPEC.md) for
the full design and roadmap.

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

## Documentation

- [SPEC.md](SPEC.md): design, data model and milestones
- [docs/modules](docs/modules/README.md): how and why each module is built (in Vietnamese)

## Data

Data: [StatsBomb Open Data](https://github.com/statsbomb/open-data). Source files are downloaded at
a pinned commit and are not redistributed in this repository.
