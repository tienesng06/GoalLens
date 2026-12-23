# 05. dbt and Alembic own different schemas

**Status:** accepted (M0)

## Context
Two kinds of tables exist. Python writes some of them and their rows must survive (`meta`, `raw`, `ml`).
Others are computed and can be rebuilt at any time (`staging`, `core`, `features`, `marts`). Two tools
managing the same table would undo each other's work.

## Decision
Alembic owns `meta`, `raw` and `ml`. dbt owns `staging`, `core`, `features` and `marts`. Neither creates or
alters anything in the other's schemas.

## Consequences
- Each table has one place where its definition is found.
- dbt drops and recreates its tables, so no foreign key can point to them. The link from
  `ml.shot_predictions` to `core.fact_shots` is a dbt test, not a constraint.
- PostgreSQL refuses a migration that changes a raw column used by a staging view. The views must be
  dropped first and rebuilt after.

See SPEC [§5.3](../../SPEC.md#53-schema-ownership-rule).
