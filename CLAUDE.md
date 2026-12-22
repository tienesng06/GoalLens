# GoalLens

Football data platform on PostgreSQL with an xG use case. A portfolio project: data engineering
first, football analytics second. [SPEC.md](SPEC.md) is the reference for design and milestones.

## How we work

- Two sessions work on this repository: a builder and a reviewer (see Session roles). The reviewer
  also turns the code into HTML artifacts that the owner studies to understand the project. Clear
  code and accurate module documents matter as much as working features.
- Work on one milestone at a time, in the order of SPEC §15. Stop at the end of each one and
  report; do not start the next without a go-ahead.
- If the spec is wrong or impractical, say so and propose a change before deviating. Update
  SPEC.md in the same commit as an agreed change.
- PostgreSQL, dbt, Airflow and Streamlit are fixed choices.
- Reply to the owner in Vietnamese. Code, comments, commits, README and SPEC are in English.
  `docs/modules/` and `docs/plans/` are in Vietnamese.

## Session roles

A session is the **builder** unless the owner says it is the reviewer.

- **Builder:** plans, writes code, tests and documents, commits and pushes. Follows the milestone
  checklist.
- **Reviewer:** reviews plans before they are approved. Reviews pushed commits only, never
  uncommitted work. Reruns tests and key numbers independently instead of trusting the report, and
  states which commit was reviewed. Then creates the study artifact in Vietnamese, with code
  excerpts taken from that commit. Does not change application code; it reports findings, and the
  builder fixes them.
- The two never share a working directory or a database. A reviewer on the same machine uses its own
  clone or worktree, with a different `COMPOSE_PROJECT_NAME` and `POSTGRES_PORT`, because the tests
  drop and recreate the `<db>_test` database.

## When to start a new conversation

Long conversations cost more tokens, and details from early on get lost or misremembered. The
repository is the memory, not the chat.

Start a new conversation:
- at the start of every milestone;
- when the task changes to something unrelated;
- after the conversation has been compacted, once the current step is finished;
- when the session repeats a mistake that was already corrected, contradicts SPEC.md, or refers to
  files or functions that do not exist.

Stay in the same conversation while planning and implementing one milestone, fixing the review
findings for it, or debugging a failure. Do not switch with a failing test nobody has explained.

When one of these signals appears, finish the current step, tell the owner, and prepare the handoff:
1. Commit and push the finished work. Never commit broken code to `main`; use a branch.
2. Bring `docs/handoff.md` up to date (see Handoff file).
3. Give the owner a short opening prompt for the new conversation.

A new conversation starts by reading this file, `docs/handoff.md`, the relevant SPEC sections, and
`git log` and `git status`. Check a fact in the code or the database before relying
on it; never rely on what an earlier conversation is said to have shown.

## Handoff file

`docs/handoff.md` is the current state of the project for a session that knows nothing. The builder
keeps it up to date; the reviewer only reads it.

- Update it when a plan is approved, when a task or module is finished, when a decision changes the
  plan, and when a problem is found that will not be fixed now. Commit it together with the work it
  describes, not at the end of the session.
- Mark a task done only after its tests pass. Name the commit or the command that proves it.
- Rewrite, do not append. It describes now, not history: git keeps the history, SPEC.md the design,
  and `docs/modules/` the explanations. Link to them instead of repeating them.
- An approved plan is saved in `docs/plans/<milestone>.md` (for example `docs/plans/m2.md`), with
  the owner's required changes merged in so no superseded part remains. The handoff only links to
  it. When a decision changes the plan, edit the plan file in the same commit.
- Keep it under about 100 lines. When a milestone ends, reduce it to one row in the table and clear
  the "In progress" section.
- If it disagrees with the code, the code is right: fix the file.

## Milestone checklist

1. Read the milestone in SPEC §15 and the sections it depends on.
2. Agree on a short plan, save it in `docs/plans/<milestone>.md` and link it from
   `docs/handoff.md`, then implement with tests. Update the handoff after each finished task.
3. Verify every acceptance criterion by running it, on real data where the spec says so.
4. Run `make lint` and `make test`.
5. Review the diff for bugs and for unnecessary complexity (see Skills).
6. Write `docs/modules/<nn>_<name>.md` following `docs/modules/README.md`. Include measured
   numbers (rows, timings) and only experiments that were actually run.
7. Update the README status and commands and `docs/handoff.md`, commit, push, and check that CI
   passes.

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
