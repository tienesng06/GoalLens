# 01. PostgreSQL only, no Spark

**Status:** accepted (M0), confirmed by the measurements of M5

## Context
Five leagues hold 5.4 million events. A tool for distributed processing would add a second engine, a
cluster to run and another place for data to be wrong.

## Decision
PostgreSQL 16 is the only store and the only SQL engine. Raw JSON, the warehouse, the model registry and
the dashboard's tables all live in one database, in separate schemas.

## Consequences
- Loading a match is one ordinary transaction, and tests run on the same engine as real data.
- Measured on a laptop with five leagues: database 6.5 GB, `transform` 46–76 s. There is no case for more
  machines.
- The raw events take most of the space (5.7 GB). Many more seasons would need partitions or a column store.

See SPEC [§5.2](../../SPEC.md#52-responsibilities-by-tool) and the timings in [plans/m5.md](../plans/m5.md).
