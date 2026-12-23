# 02. Download selected files at a pinned commit

**Status:** accepted (M1)

## Context
StatsBomb publishes its open data as a Git repository that changes over time. The project needs a few
seasons of it, and the same numbers every time.

## Decision
`goallens extract` downloads only the files of the seasons in `SCOPE`, from
`raw.githubusercontent.com` at the commit in `STATSBOMB_COMMIT_SHA`. It does not clone the repository.

## Consequences
- The same commit gives the same files, so results can be reproduced and a finished file is never
  downloaded twice.
- Corrections at the source do not arrive by themselves. Changing the commit is a deliberate step, and the
  licence must be read again then.
- The project has to do what Git would have done: retries, atomic writes and checksums.
- A schedule would find nothing new, so the Airflow DAG has none ([06](06_airflow_calls_the_cli.md)).

See SPEC [§6.1](../../SPEC.md#61-extract) and [§3.2](../../SPEC.md#32-terms-and-attribution).
