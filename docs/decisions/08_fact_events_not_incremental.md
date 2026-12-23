# 08. `fact_events` is rebuilt in full

**Status:** accepted (M5)

## Context
The plan was to make `core.fact_events` incremental if full rebuilds became slow. "Slow" was defined before
measuring: at least 60 s, and at least a third of `transform`. Both had to hold.

## Decision
Rebuild it in full. With five leagues (5.4 million rows) it took 23–37 s, or 49–57% of `transform`. The
second condition holds and the first does not.

## Consequences
- There is no code for the three ways an incremental table goes wrong: a corrected match, a match removed
  from the source, and old rows left behind after the model's SQL changes.
- Every build rewrites all rows, even when nothing changed.
- Reconsider when the table passes 60 s. The design is written down: `delete+insert` on `match_id`, with a
  test against a full rebuild for each of the three cases.

See the measurements in [plans/m5.md](../plans/m5.md) and SPEC
[§15, M5](../../SPEC.md#m5--orchestration-incremental-loads-scale).
