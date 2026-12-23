# 04. Replace a whole match instead of upserting rows

**Status:** accepted (M1)

## Context
StatsBomb corrects matches after publishing them. A correction may change, add or remove events. An upsert
handles the first two but leaves removed events in the table.

## Decision
When a match changes, one transaction deletes its events and lineups, copies in the new ones and updates the
match row. The match is the unit of loading.

## Consequences
- After a load, a match holds exactly what the source holds, removed events included.
- A failure in the middle leaves the previous version in place, and other matches still load.
- One corrected event rewrites about 3,700 rows, which `COPY` makes cheap.
- Loading the same files again changes nothing. Tests cover all three cases.

See SPEC [§6.2](../../SPEC.md#62-load) and [§6.3](../../SPEC.md#63-idempotency-guarantees-tested).
