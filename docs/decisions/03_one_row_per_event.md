# 03. Raw events are stored one row per event

**Status:** accepted (M1)

## Context
A match file is one JSON array of about 3,700 events. It could be stored as one row per file, as
one row per event, or flattened into columns while loading.

## Decision
`raw.events` has one row per event: a few key columns, the untouched event as JSONB, and the source file it
came from. Flattening is left to dbt.

## Consequences
- A bad event is rejected alone, with a reason, instead of failing the file.
- Every row can be traced to its file, commit and run.
- dbt can change how a field is read without loading again.
- Repeated JSON keys cost space: `raw.events` is 5.7 GB for five leagues, most of the database.

See SPEC [§7.2](../../SPEC.md#72-raw-alembic-written-by-the-loader) and
[modules/01_extract_raw.md](../modules/01_extract_raw.md) (in Vietnamese).
