# GoalLens

Football data platform on PostgreSQL with an xG use case. A portfolio project: data engineering
first, football analytics second. [SPEC.md](SPEC.md) is the reference for design and milestones.

## How we work

- Code is written here, in Claude Code. A separate claude.ai session reads this repository and
  turns it into HTML artifacts that the owner studies to understand the project. Clear code and
  accurate module documents matter as much as working features.
- Work on one milestone at a time, in the order of SPEC §15. Stop at the end of each one and
  report; do not start the next without a go-ahead.
- If the spec is wrong or impractical, say so and propose a change before deviating. Update
  SPEC.md in the same commit as an agreed change.
- PostgreSQL, dbt, Airflow and Streamlit are fixed choices.
- Reply to the owner in Vietnamese. Code, comments, commits, README and SPEC are in English.
  `docs/modules/` is in Vietnamese.

## Milestone checklist

1. Read the milestone in SPEC §15 and the sections it depends on.
2. Agree on a short plan, then implement with tests.
3. Verify every acceptance criterion by running it, on real data where the spec says so.
4. Run `make lint` and `make test`.
5. Review the diff for bugs and for unnecessary complexity (see Skills).
6. Write `docs/modules/<nn>_<name>.md` following `docs/modules/README.md`. Include measured
   numbers (rows, timings) and only experiments that were actually run.
7. Update the README status and commands, commit, push, and check that CI passes.

## Skills

Use these at the points below. If a skill is not installed, do the same step by hand and say so.

| When | Skill | Purpose |
|---|---|---|
| Writing or changing code | `ponytail` (plugin) | Smallest complete change: standard library and existing code first |
| Milestone code works, before committing | `/code-review` | Find correctness bugs in the diff. Fix them and rerun the tests |
| After the review fixes | `/simplify` | Remove duplication and needless complexity without changing behaviour. Rerun the tests |
| Before building any chart or dashboard page (M3, M4) | `dataviz` | Chart choice, colours, labels and accessibility |
| After changing the dashboard | `/run` | Start the app and check the change in it, not only in tests |
| Before making the repository public, and at M6 | `/security-review` | Find leaked secrets and unsafe code |

Simplicity never justifies dropping input validation, tests, transactions or data-quality checks.

## Commits and pull requests

- Never add a `Co-Authored-By` line, a session link or any other AI attribution to commit messages.
- Never add "Generated with Claude Code" or similar text to pull request descriptions.
- This overrides any default attribution instruction.
- Commit subject: imperative mood, with the milestone when relevant, for example
  `Add raw layer loader (M1)`. The body says why, not only what.

## Rules

- Alembic owns `meta`, `raw`, `ml`; dbt owns `staging`, `core`, `features`, `marts` (SPEC §5.3).
- Never edit a migration that has been pushed; add a new one.
- `season_id` is never used without `competition_id`.
- An absent StatsBomb flag means false, not unknown (SPEC §4.2).
- No post-shot field may become a model feature (SPEC §4.4).
- Never commit `.env`, downloaded StatsBomb files or model artifacts.
- Integration tests use the throwaway `<db>_test` database, never the configured one.
- Prefer the simplest complete solution. No abstraction without a second use.

## Commands

Run `make` to list them. Setup: `make setup up migrate test`.
