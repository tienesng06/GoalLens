# GoalLens — Project Specification

**Version:** 2.1 (supersedes v1.0; 2.1 adds club and league analysis)
**Project:** End-to-end football data platform with an Expected Goals (xG) use case
**Sport:** Football (soccer)
**Primary outputs:** A reproducible, tested, orchestrated data pipeline on PostgreSQL; an xG model
built on top of it; a Streamlit dashboard that reads curated data.

---

## 0. What changed from v1.0

v1.0 was a data-science project with a database attached. v2.0 makes the data platform the
backbone and keeps xG as the use case that proves the data is usable. The ML methodology of v1.0
(match-aware split, leakage controls, calibration, baseline comparison) is retained unchanged in
substance.

| Area | v1.0 | v2.0 | Reason |
|---|---|---|---|
| Positioning | DS/ML first | Data Engineering first, xG as use case (~60/30/10 DE/ML/app) | Career target: data roles in Vietnam, football analytics in Europe |
| Data layers | Raw + "clean shot table" | `raw → staging → core → features → marts`, plus `meta` and `ml` | Separation of concerns, rebuildability, lineage |
| Events stored | Shots only | All events | Context features (assist type, game state) and realistic data volume |
| Transformations | Python scripts | dbt (SQL) on PostgreSQL | Testable, documented, lineage-aware SQL |
| Orchestration | None | Apache Airflow | Scheduling, retries, observable runs |
| Season key | `season_id` alone | `(competition_id, season_id)` | StatsBomb reuses `season_id` across competitions (verified, §3.3) |
| Lineups | Not modelled | `fact_player_appearances` | Player–team–match relation, minutes, per-90 metrics |
| Idempotency | "Upsert" | Replace-by-match in one transaction + checksum/`last_updated` skip | Upsert cannot remove events the source deleted |
| Reproducibility | "Record data version" | Download selected files pinned to a git commit SHA, with SHA-256 checksums | Exact, verifiable inputs |
| Raw duplication | `raw_event` JSONB in `shots`, `source_metadata` in `matches` | Raw lives only in `raw.*`; traceability via `event_id` + `source_file_id` | Single source of truth |
| Benchmark | None | `statsbomb_xg` stored as an external benchmark (never a feature) | Compare against a commercial model |
| Predictions | Streamlit calls model | Batch scoring job writes `ml.shot_predictions`; Streamlit reads only | Decoupled, fast dashboard |
| Model versions | Free-text `model_version` | `ml.model_registry` with metadata and an active flag | Traceable model lineage |
| Migrations | Alembic "if schema evolves" | Alembic from Milestone 0 | The schema will evolve |
| Data quality | Log rejected rows | dbt tests + `meta.rejected_records` + `meta.dq_results` + schema-drift detection | Measurable, queryable data quality |
| Analysis levels | Match, player | Match, player, club, league — gated by data coverage (§3.5) | Answers football questions at the level clubs and analysts use |
| Test data | Not specified | Synthetic JSON fixtures | Deliberate edge cases; no redistribution of source data |

---

## 1. Project Overview

GoalLens ingests public football event data, models it into an analytical warehouse on PostgreSQL,
and uses that warehouse to train and serve an Expected Goals model. A Streamlit dashboard exposes
matches, shots, players and model quality.

The central analytical question is unchanged:

> Given the information available about a shot at the moment it is taken, how likely is it to
> result in a goal?

An xG value of `0.30` means the model estimates a 30% chance of scoring for a shot with those
characteristics. It is an estimate, not a measure of the shot's actual outcome.

The central engineering question is:

> Can a new developer reproduce the exact same warehouse, model and dashboard from a pinned data
> version with a handful of documented commands, and can the pipeline absorb new or corrected
> source data without manual intervention?

### MVP deliverables

1. Pinned, checksummed, incremental extraction of selected StatsBomb Open Data files.
2. Idempotent loading into a raw layer with run tracking and rejected-record logging.
3. dbt project building staging, core (dimensional), features and marts, with data tests.
4. Airflow DAGs orchestrating ingestion/transformation/scoring and model training.
5. Evaluated xG model (baseline + Logistic Regression) registered with metadata.
6. Batch scoring that writes predictions to PostgreSQL.
7. Streamlit dashboard (match, player, club and league analysis) that reads only curated tables.
8. Unit, integration, dbt and DAG tests running in CI; reproducible setup documentation.

---

## 2. Goals and Non-Goals

### Goals

**Data engineering**
- Reproducible extraction pinned to a source commit.
- Idempotent, incremental loading that handles source corrections.
- Layered warehouse with explicit ownership of each schema.
- Automated data-quality tests with stored, queryable results.
- Orchestrated pipeline with retries and run history.
- Observability: every row traceable to a source file, commit and pipeline run.

**Analytics / ML**
- Leakage-safe xG model evaluated on held-out matches against a baseline.
- Calibrated, honestly reported probability quality.
- Benchmark against StatsBomb's own xG.

**Application**
- Dashboard for matches, players, clubs, leagues and model evaluation, reading curated data only.

### Non-goals for the first release

- Spark, Kafka, streaming or real-time ingestion. The full scope is a few million events, which
  PostgreSQL handles comfortably; distributed tooling would add cost without benefit.
- Cloud warehouses, Kubernetes, managed orchestration or cloud deployment.
- Injury prediction, match-outcome prediction, video/tracking/pose data.
- Claiming xG alone measures finishing skill or overall player quality.
- Multi-user platform, authentication or billing.
- Gradient boosting, 360 data and FastAPI before the MVP is complete (see §17).

---

## 3. Data Source and Data Policy

### 3.1 Source

- **Repository:** https://github.com/statsbomb/open-data
- **Access method:** HTTPS download of individual files from
  `https://raw.githubusercontent.com/statsbomb/open-data/<COMMIT_SHA>/data/...`.
  The full repository is several GB; cloning it is unnecessary.
- **Pinned commit (initial):** `4b73468fc5b0f1950f9f66fada70ad3a4f9327cb`
  (repository `HEAD` on 2026-11-27). Changing the pin is a deliberate, recorded action.

### 3.2 Terms and attribution

The repository README (read at the pinned commit) states that data is made available for public
research and genuine interest in football analytics, and that anyone who publishes, shares or
distributes research, analysis or insights based on the data must state the data source as
StatsBomb and use the StatsBomb logo, available in their
[media pack](https://statsbomb.com/media-pack/).

The repository also holds `LICENSE.pdf`, the StatsBomb Public Data User Agreement (read at the pinned
commit; sha256 `a5462e69aeb71a39268b760b110c5c2190a2e0cee3015ba976f66bd71f6c2bb4`). Using the data means
accepting it. What binds this project:

| Clause | Rule |
|---|---|
| 1.2.1 | Do not edit, distort, distribute, reproduce, sell or otherwise provide the data to a third party |
| 1.2.2 | Do not commercially exploit the data or any analysis derived from it |
| 1.4 | Any published analysis carries the StatsBomb logo |

Rules for this project:
- README, dashboard and published analysis credit "Data: StatsBomb Open Data" and display the StatsBomb
  logo.
- The logo is `img/SB - Icon Lockup - Colour positive.png` of the official repository at the pinned
  commit (sha256 `8ba5480785f0dc4be2342ec47c70509483eb79287f85f92be1dfba36fc2872a7`), because the media
  pack cannot be downloaded by script. The file is used as it is: not recoloured, not cropped, no
  version for a dark background.
- Commercial use of the data, or of any analysis made from it, is forbidden.
- Raw source files are not committed (`data/landing/` is git-ignored), and nothing published contains
  rows of the source data.
- Test fixtures are synthetic, not copies of source files.
- Re-read the README and `LICENSE.pdf` whenever the pinned commit changes.

### 3.3 Verified facts at the pinned commit

| Fact | Value |
|---|---|
| Competition–season rows in `competitions.json` | 80 |
| `season_id = 27` (2015/2016) is used by | Premier League (2), La Liga (11), Serie A (12), Ligue 1 (7), 1. Bundesliga (9), Champions League (16) |
| Premier League 2015/16 matches (`matches/2/27.json`) | 380, dated 2015-08-08 to 2016-05-17 |
| 360 data for Premier League 2015/16 | Not available |
| Events per match (sample) | ~3,700 events, ~3.2 MB JSON |
| Match metadata | `last_updated`, `last_updated_360`, `match_week`, `metadata.data_version` = `1.1.0` |

Consequence: a `seasons` table keyed by `season_id` alone is incorrect. The natural key is
`(competition_id, season_id)`.

### 3.4 Scope

**Phase 1 (Milestones 1–4):** Premier League 2015/16 — 380 matches, roughly 1.4 M events,
roughly 10 k shots, roughly 1.2 GB of JSON. A full season supports a chronological split and is
large enough for a stable xG model.

**Phase 2 (Milestone 5):** the other 2015/16 leagues, to exercise incremental loading and scale.

| Competition 2015/16 | Matches at pinned commit | Note |
|---|---|---|
| Premier League | 380 | Full season |
| La Liga | 380 | Full season |
| Serie A | 380 | Full season |
| Ligue 1 | 377 | Near-complete |
| 1. Bundesliga | 34 | **Single club** — every match involves Bayer Leverkusen; not a league season |

Coverage per competition-season is reported by `marts.mart_coverage` and shown in the dashboard.

### 3.5 Coverage classes and what they allow

Club and league metrics are only meaningful when the underlying matches are complete. Counting
matches per team at the pinned commit shows that most competition-seasons are not:

| Competition | Coverage at pinned commit |
|---|---|
| Premier League | 2015/16 full; 2003/04 is Arsenal only (38 matches) |
| La Liga | 2015/16 full; the other seasons from 2004/05 to 2020/21 contain only Barcelona matches |
| Serie A | 2015/16 full |
| Ligue 1 | 2015/16 near-complete (377 of 380); 2021/22 and 2022/23 are Paris Saint-Germain only |
| 1. Bundesliga | 2015/16 and 2023/24 are Bayer Leverkusen only (34 matches each) |
| Champions League | **One match per season** in all 18 available seasons |

Each competition-season gets a `coverage_class`, derived from matches per team against the
expected number of matches (kept in a dbt seed):

| Class | Rule | League analysis | Club analysis |
|---|---|---|---|
| `full` | At least 95% of expected matches, and every team at least 90% | Yes | All clubs |
| `single_club` | Not `full`; one club appears in every match, with at least 10 matches | No | That club only |
| `sparse` | At least one match loaded, and neither of the above | No | No; match and player shot maps only |
| `not_loaded` | No match loaded | No | No |

`full` also requires a row in the seed `expected_season_matches` (teams, expected matches) and
every expected team to be present. `single_club` needs no seed row. Two `warn` tests watch the
seed: a loaded season that has no seed row and no club in every match
(`assert_seasons_have_seed`), and a seeded season with fewer matches than expected
(`assert_matches_not_below_expected`).

- Near-complete seasons name their missing matches (seed `missing_matches`). Their computed table
  differs from the official one by exactly those matches (tested); outside scores never enter a mart.
- Champions League analysis is therefore not possible with this source beyond individual matches.
  It needs another, properly licensed source (§17).
- Knockout tournaments such as the World Cup have no league table and are outside this
  classification until they enter scope.

---

## 4. Source Data Semantics

These rules are derived from inspecting the source and must be documented in
`docs/source_semantics.md` and covered by tests.

### 4.1 Coordinates

- Pitch is 120 × 80 units. Origin is the top-left corner from the attacking team's perspective.
- StatsBomb normalises every event so that the acting team attacks towards `x = 120`.
- Goal centre is `(120, 40)`; posts at `(120, 36)` and `(120, 44)`.
- Valid locations: `0 ≤ x ≤ 120`, `0 ≤ y ≤ 80`. Out-of-range rows are kept in `fact_events` and
  `fact_shots` with `has_valid_location = false`, and listed with a reason code in
  `core.flagged_events`. M4 drops them from the training set. Measured traps are in
  `docs/source_semantics.md`.

### 4.2 Optional boolean flags

Flags such as `under_pressure`, `shot.first_time`, `shot.one_on_one`, `shot.aerial_won` are
**omitted when false**, not set to `false` or `null`. In the sample match, all 33 shots had
`statsbomb_xg`, but only 9 had `under_pressure` and 3 had `one_on_one`. Staging maps an absent
flag to `false`. (v1.0 treated these as "nullable if unavailable", which would have encoded most
rows as missing.)

### 4.3 Shots and target

- A shot is an event with `type.name = 'Shot'`. `shot_id` = the source event UUID.
- `is_goal = 1` iff `shot.outcome.name = 'Goal'`; every other outcome (Blocked, Off T, Post,
  Saved, Saved Off Target, Saved to Post, Wayward) maps to `0`. Unknown outcomes fail the
  `accepted_values` test rather than silently mapping to `0`.
- **Penalty shootouts** (`period = 5`) are not in-game shots. They are excluded from
  `core.fact_shots` and counted in the DQ report.
- **In-game penalties** (`shot.type.name = 'Penalty'`) remain in `fact_shots` with
  `is_penalty = true`, but are excluded from the Logistic Regression training set (§10.4).
- **Own goals** are not shot events. They appear as separate `Own Goal Against` / `Own Goal For`
  events and are modelled in `core.fact_own_goals`.
- Reconciliation rule (dbt test): for every match and team,
  `team score = goals from fact_shots (periods 1–4) + own goals in that team's favour`.

### 4.4 Post-shot and leakage-prone fields

Never used as model inputs:

| Field | Why |
|---|---|
| `shot.outcome`, `is_goal` | Target |
| `shot.end_location` | Where the ball ended — post-shot |
| `shot.statsbomb_xg` | Another model's output. Stored for benchmarking only |
| `related_events` | May reference post-shot events (goalkeeper saves, blocks) |
| Goalkeeper events after the shot | Post-shot |
| Full-match totals, final score | Computed using events after the shot |
| `match_id`, `player_id`, `team_id`, `event_id` | Allow memorisation of rows |

`shot.freeze_frame` is a snapshot at the moment of the shot, so it is valid at prediction time.
It is deferred to a later feature set (§17).

---

## 5. Architecture

### 5.1 Data flow

```text
StatsBomb open-data @ pinned commit SHA
        │  extract (Python): manifest → diff → download → SHA-256
        ▼
data/landing/<sha>/...json                          (git-ignored, immutable)
        │  load (Python): validate envelope, COPY, replace-by-match
        ▼
raw.*        source JSONB + source_file_id (run via raw.matches)    ┐
meta.*       pipeline_runs, source_files, rejected_records,         │ owned by
             schema_drift, dq_results                               │ Alembic +
        │                                                           │ Python
        │  dbt build                                                ┘
        ▼
staging.*    typed, flattened, one model per source entity          ┐
core.*       dimensional model: dims + facts                        │ owned by
features.*   model input table (raw inputs + SQL context features)  │ dbt
        │                                                           ┘
        │  Python: train (on demand) / batch score (every run)
        ▼
ml.*         model_registry, shot_predictions                       (Alembic + Python)
        │  dbt build (marts)
        ▼
marts.*      dashboard-ready tables                                 (dbt)
        │
        ▼
Streamlit    reads marts.*, ml.model_registry and the run tables of meta.* (§12)

Airflow orchestrates every step above by calling the same CLI commands a developer runs by hand.
```

### 5.2 Responsibilities by tool

| Tool | Responsibility | Not responsible for |
|---|---|---|
| Python (`goallens` package) | Extract, load, run tracking, drift detection, feature geometry, training, scoring, registry | SQL transformations |
| PostgreSQL | Storage, constraints, transactions, indexes | Business logic in triggers/stored procedures |
| Alembic | DDL for `meta`, `raw`, `ml` schemas | dbt-owned schemas |
| dbt | `staging`, `core`, `features`, `marts` models and data tests | Writing to `meta`/`raw`/`ml` |
| Airflow | Scheduling, dependencies, retries, run visibility | Business logic (DAGs only call the CLI) |
| Streamlit | Presentation | Writing data, transformations, live scoring (except the calculator page) |

### 5.3 Schema ownership rule

Alembic owns `meta`, `raw` and `ml`. dbt owns `staging`, `core`, `features` and `marts`. Neither
tool creates or alters objects in the other's schemas.

Consequence: dbt rebuilds tables, so a database-level foreign key from `ml.shot_predictions` to
`core.fact_shots` would break on every rebuild. That relationship is enforced by a dbt
`relationships` test instead, and documented as such.

The staging views read `raw` tables, so PostgreSQL refuses a migration that alters or drops a raw
column a view uses. Drop the dbt views first (or let the migration drop them and rerun
`goallens transform` after it), then migrate.

### 5.4 Architecture decisions

Each decision gets a short record in `docs/decisions/` (context → decision → consequences):

1. PostgreSQL only; no Spark (data volume does not justify it).
2. Download selected files by commit SHA instead of cloning the repository.
3. Raw events stored one row per event (JSONB), not one row per file.
4. Replace-by-match instead of row-level upsert.
5. dbt for SQL transformations; Alembic for Python-written schemas; ownership split as §5.3.
6. Airflow DAGs call the CLI; logic stays in the package.
7. Batch scoring instead of on-the-fly scoring in the dashboard.
8. `fact_events` rebuilt in full, not incremental: 23–37 s measured, threshold 60 s (M5).
9. The test set opened once, and `TRAIN_SCOPE` separate from `SCOPE`.

---

## 6. Ingestion Design

### 6.1 Extract

1. Read config: `STATSBOMB_COMMIT_SHA`, target `(competition_id, season_id)` list.
2. Download `competitions.json` and the selected `matches/<competition_id>/<season_id>.json` files.
3. Build a **manifest** of required files: one `events/<match_id>.json` and one
   `lineups/<match_id>.json` per match.
4. **Diff** each match record in the matches file against `raw.matches.payload`. File checksums
   are unknown before downloading, so the record (which carries `last_updated`) decides:
   - fetch events and lineups for a match that is new or whose record changed;
   - skip it otherwise. `--full` fetches every match, for a source that changes events without
     changing the match record; it matters only after changing the pinned commit.
   Files at a commit SHA never change, so a file already landed for this commit is never fetched
   again (this makes a rerun after a partial failure resume where it stopped).
5. Write files under `data/landing/<sha>/...` atomically (temporary name, then rename). Never
   modify a landed file.
6. Retry transient errors (HTTP 429/5xx, connection errors, truncated bodies) with exponential
   backoff; other HTTP errors fail at once. Failed files are listed and the command exits non-zero;
   the other files still land. Extract reads the database but writes no rows.

Rerunning with the same commit downloads and loads nothing — a fast, observable no-op.

### 6.2 Load

1. Take a PostgreSQL advisory lock (a second load exits at once). Mark runs left `running` by a
   killed process as `failed` (`interrupted`). Open a `meta.pipeline_runs` row (`status = running`).
2. Register each file in `meta.source_files` (path, commit SHA, SHA-256, size, entity, match_id).
   A match is skipped when its record and both files' SHA-256 equal the loaded version.
   `competitions.json` is always parsed; a row is updated only when its payload differs.
3. Validate the **envelope** of each record (JSON parses, required ids present, expected types).
   Invalid records go to `meta.rejected_records` with a reason code. Content-level rules
   (coordinates, categories) are dbt tests, not loader logic.
4. **Replace-by-match**, per match, in one transaction:
   `DELETE` the match's rows from `raw.events` and `raw.lineups`, bulk insert (`COPY`) the new rows,
   upsert the `raw.matches` row. Either the whole match is replaced or nothing changes.
   A match with no valid event, or without exactly two valid lineups, fails and keeps its previous
   version. A failed match does not stop the others, but the run ends `failed`; a database error or
   Ctrl-C stops the whole run and marks it `failed`. Matches loaded earlier but absent from the
   current matches file are reported in `stats.stale_matches`, never deleted.
5. Run **schema-drift detection**: compare observed JSON key paths with a committed list of known
   paths per entity; record new or missing paths in `meta.schema_drift` (warning, not failure).
6. Close the run with status and counts (files, matches, events, shots, rejected rows). Shots and
   goals here are raw counts (`type.name = 'Shot'`, outcome `Goal`), shootouts included; the
   semantic rules of §4.3 apply from M2.

### 6.3 Idempotency guarantees (tested)

- Loading the same files twice yields identical row counts and contents.
- A changed match file replaces that match's events completely, including deleting events the
  source removed.
- A failure mid-match leaves the previous version of that match intact.

### 6.4 Findings and proposals for M1

Found by surveying 30 Premier League 2015/16 matches (104,115 events) before implementation.
All seven were accepted for M1, with the adjustments folded into §6.1, §6.2 and §7 (required
paths are those present in every record of an entity; the list is `src/goallens/known_keys.json`,
rebuilt with `goallens known-keys`).

- **Most event keys are optional.** For example `location` is absent from some events,
  `shot.freeze_frame` from one of 772 shots, and `shot.key_pass_id` from about a quarter of them.
  The list of known key paths should separate required paths (present in every record) from optional
  ones. Report `missing` only for required paths and `new` for paths in neither list.
- **Build the list from all 380 matches**, not from a sample: some keys are very rare
  (`shot.follows_dribble` occurred once).
- **Skip decision.** File checksums are unknown before downloading, so extraction can only compare
  the match record in the matches file (which contains `last_updated`) with `raw.matches.payload`.
  Checksums decide whether a landed file must be reloaded. A `--full` option covers the case where
  the source changes events without updating the match record.
- **Current files per match.** Storing `events_file_id`, `lineups_file_id` and `run_id` on
  `raw.matches` makes the loaded version of a match atomic with its data.
- **Redundant index.** The unique `(match_id, event_index)` index already serves lookups by
  `match_id`, so a separate index is unnecessary.
- **Partial failure.** One bad match should not stop the others, but the run must end as `failed`
  with a non-zero exit code. A rerun then loads only what is missing.
- **Overlapping runs** should be prevented, for example with a PostgreSQL advisory lock.

---

## 7. Data Model

Columns listed are the minimum. Exact types and constraints live in Alembic migrations and dbt
schema YAML, which are the source of truth.

### 7.1 `meta` (Alembic)

- **`pipeline_runs`** — `run_id` (UUID, PK), `trigger` (`cli`/`airflow`), `commit_sha`,
  `scope` (JSONB), `started_at`, `finished_at`, `status` (`running`/`success`/`failed`),
  `stats` (JSONB).
- **`source_files`** — `source_file_id` (PK), `file_path` (relative to `data/`, without the
  commit), `commit_sha`, `sha256`, `size_bytes`, `entity`, `match_id` (nullable), `retrieved_at`,
  `loaded_run_id` (FK). Unique `(file_path, sha256)`: one row per distinct content, so
  `commit_sha` and `loaded_run_id` record the commit and run where that content was **first**
  seen. The run that loaded the current version of a match is `raw.matches.run_id`.
- **`rejected_records`** — `id`, `run_id`, `stage` (`extract`/`load`/`transform`),
  `source_file_id`, `record_key`, `reason_code`, `details` (JSONB), `created_at`.
- **`schema_drift`** — `id`, `run_id`, `entity`, `key_path`, `change` (`new`/`missing`),
  `source_file_id`.
- **`dq_results`** — `id`, `run_id`, `invocation_id`, `unique_id`, `resource_type`
  (`test`/`unit_test`/`model`/`seed`/`invocation`), `node_name`, `model` (for a test: the model it tests),
  `status`, `failures`, `message`, `executed_at`, `step` (`core`/`marts`). Written by
  `goallens transform` (`core`: staging, core, features) and `goallens marts` from dbt's
  `run_results.json` and `manifest.json`, also when the build fails; one `invocation` error row
  when dbt wrote no results. `run_id` is the load whose raw data the build read: the latest load for
  `core`, the latest core build's `run_id` for `marts`.

`pipeline_runs` rows are written by `goallens load`; extract writes none. One Airflow run is one row,
with `trigger = 'airflow'` (`goallens load --trigger airflow`); a run whose extract failed is visible in
Airflow only.

### 7.2 `raw` (Alembic; written by the loader)

- **`competitions`** — PK `(competition_id, season_id)`, `payload` JSONB, `source_file_id`, `loaded_at`.
- **`matches`** — PK `match_id`, `competition_id`, `season_id` (FK → `competitions`),
  `last_updated` (`timestamp` without time zone: the source gives none), `payload`,
  `source_file_id` (the matches file), `events_file_id`, `lineups_file_id`, `run_id`, `loaded_at`.
  The file ids and `run_id` change in the same transaction as the match's events and lineups.
- **`lineups`** — PK `(match_id, team_id)`, `payload`, `source_file_id`, `loaded_at`.
- **`events`** — PK `event_id` (UUID), `match_id`, `event_index`, `payload`, `source_file_id`,
  `loaded_at`. Unique `(match_id, event_index)`; its index also serves lookups by `match_id`.

Traceability: a raw event or lineup row reaches its file and commit through `source_file_id`, and
its run through `raw.matches.run_id`. `competitions.json` is loaded whole (all rows), by upsert.

### 7.3 `staging` (dbt)

One model per source entity. Responsibilities: cast types, flatten JSON, rename consistently, map
absent flags to `false` — no joins, no business rules.

`stg_competitions`, `stg_matches`, `stg_lineup_players`, `stg_events` (common event columns),
`stg_starting_xi` (players of the `Starting XI` events), `stg_shots`, `stg_own_goals`.
`stg_passes` (kind of pass, for `assist_type`). `stg_player_positions` is added when a model needs
it.

Materialisation: views by default. `stg_events` and `stg_shots` are tables if measured query time
requires it.

### 7.4 `core` (dbt)

| Model | Grain | Key columns |
|---|---|---|
| `dim_competition_season` | competition × season | `competition_id`, `season_id`, names, gender, coverage flags |
| `dim_match` | match | `match_id`, `competition_id`, `season_id`, `match_date`, `kick_off`, `match_week`, `home_team_id`, `away_team_id`, `home_score`, `away_score`, `data_version`, `last_updated` |
| `dim_team` | team | `team_id`, `team_name`, `team_gender` |
| `dim_player` | player | `player_id`, `player_name`, `player_nickname`, `country` |
| `fact_player_appearances` | player named in a team's lineup × match, unused substitutes included | `match_id`, `team_id`, `player_id`, `jersey_number`, `is_starter` (from the `Starting XI` event), `appeared`, `sent_off`, `seconds_played` (unrounded; the one to sum), `minutes_played` |
| `fact_events` | event | `event_id`, `match_id`, `event_index`, `period`, `minute`, `second`, `type_name`, `team_id`, `player_id`, `possession`, `play_pattern`, `x`, `y`, `has_valid_location`, `under_pressure` |
| `fact_shots` | shot (periods 1–4) | `shot_id`, `match_id`, `team_id`, `player_id`, `event_index`, `period`, `minute`, `second`, `x`, `y`, `body_part`, `shot_type`, `technique`, `play_pattern`, `under_pressure`, `first_time`, `one_on_one`, `key_pass_id`, `is_penalty`, `is_goal`, `outcome_name`, `end_x`, `end_y`, `end_z`, `statsbomb_xg`, `has_valid_location` |
| `fact_own_goals` | own goal | `event_id`, `match_id`, `benefiting_team_id`, `period`, `minute` |

Post-shot columns (`outcome_name`, `end_*`, `statsbomb_xg`) are kept in `fact_shots` for analysis
and tagged `post_shot` in dbt metadata. The feature allowlist (§10.3) excludes them.

`core.flagged_events` lists events kept in core but excluded by a content rule, one row per event
× reason (`location_out_of_range`, `penalty_shootout`).

`minutes_played` is the actual time on the pitch, **added time included**, periods 1–4 only: a
player who plays a whole match gets the match's duration (96.4 minutes on average in PL 2015/16),
not 90, so per-90 values are about 7% lower than on sites that count 90 minutes per match. It is
derived from events, not lineups: time = period start + timestamp clamped to the period's length
(a period ends at the latest `Half End`); a player comes on in `Starting XI`, as a substitution
replacement or with Player On, and goes off when substituted, with Player Off, or with a Red Card
or Second Yellow while on the pitch. The derivation and its tests are in
`docs/modules/02_staging_core.md`.

### 7.5 `features` (dbt)

- **`shot_model_input`** — one row per eligible shot (in-game, not a penalty, valid location): raw
  inputs (`x`, `y`, categorical columns,
  flags) plus SQL-derived context features that use only earlier events:
  - `assist_type` — from the key pass (`key_pass_id` → pass), first match wins: `through_ball`,
    `cut_back`, `set_piece` (corner or free kick, the meaning of `mart_match_shots.situation`),
    `cross`, `pass` (any other, throw-ins included), `none` (no key pass);
  - `score_diff_before_shot` — the shooting team's goal difference from goals and own goals with a
    lower `event_index` in the same match (window function).

  It also carries `match_id` and `match_date` for splitting, plus the target, all clearly
  separated from feature columns.

Geometric features (distance, angle) are **not** computed in SQL. They are computed in Python
(`goallens.ml.shot_features`) so that training and batch scoring share one implementation.

### 7.6 `ml` (Alembic; written by Python)

- **`model_registry`** — `model_version` (PK, `logreg-<hash>`, §10.7), `model_type`,
  `artifact_path`, `artifact_sha256`, `feature_list` (JSONB), `training_scope` (JSONB),
  `split` (JSONB: method, cutoffs, seed), `metrics` (JSONB), `package_versions` (JSONB),
  `penalty_xg` and `baseline_xg` (goal rates of the training set, §10.4), `trained_at`, `is_active`.
  Partial unique index: at most one active model.
- **`shot_predictions`** — one row per shot of `core.fact_shots` and scored version. PK
  `(shot_id, model_version)`, `model_version` FK → `model_registry`, `predicted_xg`
  (`numeric(7,6)`, so totals are exact; CHECK `0 ≤ predicted_xg ≤ 1`), `method`
  (`model`/`penalty_rate`/`baseline_rate`), `run_id` (the load core was built from),
  `core_invocation_id` (the core build that was scored), `scored_at`. Relationship to
  `core.fact_shots` enforced by a dbt test (§5.3).

### 7.7 `marts` (dbt)

| Model | Purpose |
|---|---|
| `mart_coverage` | Matches, events, shots, goals per competition-season; partial-coverage flags |
| `mart_match_shots` | Shot-level rows with team/player names, `situation`, the xG in use (`xg`, `xg_source`) and StatsBomb xG |
| `mart_match_summary` | Per match × team: shots, goals, xG, npxG, StatsBomb xG |
| `mart_club_season` | Per club × competition-season: matches, points, goals for/against, xG and npxG for/against, xG difference, goals − xG, shots for/against, xG per shot, home/away and set-piece splits |
| `mart_club_match_trend` | Per club × match in date order: xG for/against, cumulative points, rolling 5-match xG difference |
| `mart_league_table` | Per `full` competition-season × club: rank by points, rank by xG difference, and the gap between them (`rank_gap`, positive: higher in the table than by xG difference) |
| `mart_league_season` | Per `full` competition-season: goals, shots and xG per match, conversion rate, xG per shot, home advantage, points spread |
| `mart_missing_matches` | The matches of a `full` season that the source lacks, for display only |
| `mart_player_season` | Per player × team × competition-season: matches, minutes, shots, goals, xG, npxG, goals − xG, per-90 values, sample-size fields |

Definitions:
- **xG in use.** `xg` and every column built on it hold the xG named by
  `mart_match_shots.xg_source`: the active `model_version`, or `statsbomb` while no model is active.
  The two are never mixed: a shot without a prediction fails the build. `xg_method` says how each
  shot got its value (`model`, `penalty_rate`, `baseline_rate`, `statsbomb`). Only `mart_match_shots`
  defines xG. `statsbomb_xg` stays as the benchmark.
- **Own goals** count in `goals` (the official score) but have no xG, so `goals_minus_xg` compares
  xG with goals from shots only. For a club, `goals_against_minus_xga` does the same in defence,
  where a **positive value is bad**.
- **`situation`:** `penalty`; `set_piece` when the possession began with a corner or a free kick
  (`play_pattern`); otherwise `open_play`, throw-ins included.
- **Small sample:** a player-season under 450 minutes (`player_min_minutes`, measured in
  `docs/plans/m3.md`).
- **Coverage (§3.5) is applied in the marts**, not by the reader: `mart_club_*` hold only the clubs
  allowed, `mart_league_*` only `full` seasons. Both read `coverage_class` from
  `dim_competition_season`.
- **Rank:** points, then the season's `tiebreak` from the seed `expected_season_matches`:
  `goal_difference` (goal difference, goals scored) or `head_to_head` (points, then goal difference, in
  the matches between all clubs level on points; then as `goal_difference`). Clubs level on everything
  share a rank. A `full` season without a tiebreak is an error, never ranked by a default.
- Values are not rounded; the dashboard rounds for display.

### 7.8 Database rules

- Natural source identifiers are preserved and used as keys.
- Unique constraints back every idempotency guarantee.
- Index columns that dashboards filter on (`match_id`, `team_id`, `player_id`,
  `competition_id`, `season_id`, `model_version`) — via migrations or dbt post-hooks. Marts with one
  row per season or per club-season have at most a few hundred rows and get no index.
- Partitioning only if a measured query justifies it.
- No manual DDL against a deployed schema; migrations or dbt only.
- No `.env` files or passwords in Git.

---

## 8. Data Quality

### 8.1 dbt tests (run in every pipeline run)

| Category | Examples |
|---|---|
| Keys | `unique` + `not_null` on every primary key; unique `(competition_id, season_id)` |
| Relationships | shots → matches, teams, players; predictions → shots; appearances → players |
| Accepted values | shot outcome, shot type, body part, play pattern, period ∈ {1,2,3,4} for `fact_shots` |
| Ranges | `0 ≤ x ≤ 120`, `0 ≤ y ≤ 80` where `has_valid_location` (a `warn` test counts the rows outside); `0 ≤ statsbomb_xg ≤ 1`; `0 ≤ minutes_played ≤` match duration |
| Minutes | at most 11 players on the pitch; on/off changes alternate; for teams without dismissal or Player Off, `fact_player_appearances.seconds_played` totals exactly 11 × duration; minutes > 0 iff the lineup has a position spell |
| Reconciliation | match score = shot goals + own goals (§4.3) |
| Volume | each loaded match has > 0 events and a plausible shot count (warn outside 5–60) |
| Season totals | in each `full` league, summed goals for = goals against and summed xG for = xG against; each club's goals and xG equal those in `dim_match` and `fact_shots` (the only check for `single_club`); each club's points derive from its match results; player-season totals equal core |
| Official table | every `full` season has a complete table in the seed `official_league_tables`, and `mart_league_table` equals it in every column. Matches the source lacks are named with their score in the seed `missing_matches`, exactly as many as are missing, and added before comparing; only for such a season is `rank` not compared |
| Unit tests | `coverage_class` rules, tied ranks, the 5-match window, `single_club` filtering, on made-up rows |
| Coverage class | `mart_league_*` contain only `full` competition-seasons |
| Coverage | each loaded match has events and a lineup for exactly two teams (a broken match already fails the load run); matches loaded versus expected is reported in `dim_competition_season`, with a `warn` test when below |

Severity: key, relationship and reconciliation failures are `error` (the pipeline stops before
scoring); volume and plausibility checks are `warn`.

There are two builds, because marts need the scores and the scores need core and features:
`goallens transform` excludes `marts source:ml`, `goallens marts` selects them. With dbt's default
(eager) indirect selection every test that touches a mart or an `ml` table runs in the second, so
the halves are exact complements (tested). `score` and `marts` refuse to run unless the latest core
build passed.

### 8.2 Recording results

- Loader rejects → `meta.rejected_records`.
- Rows excluded by content rules (e.g. invalid coordinates) stay in core and are listed in
  `core.flagged_events` with a reason code, so exclusions are countable and explainable. Nothing
  is deleted; each consumer filters (M4 drops `has_valid_location = false` from training).
- dbt `run_results.json` → `meta.dq_results` after each build.
- Schema drift → `meta.schema_drift`.

---

## 9. Orchestration (Apache Airflow)

### 9.1 Principles

- Every task calls a `goallens` CLI command or `dbt`. The full pipeline also runs without Airflow
  (`make pipeline`).
- Tasks are idempotent and safe to retry.
- Airflow runs in a separate Docker Compose profile (`airflow`), so the core project does not
  require it.
- Airflow's metadata database is a separate PostgreSQL service, never the GoalLens database.
- dbt runs in its own virtual environment inside the Airflow image, to avoid dependency conflicts.
  Start with `BashOperator`; astronomer-cosmos is an optional later improvement.
- Airflow 3.4.1 with `LocalExecutor`: api-server, scheduler and dag-processor; no triggerer, since no
  task is deferred. The page is on localhost:8081 only.
- `make airflow-up` builds the image from `git archive HEAD` every time, so it runs committed code and
  cannot contain `.env`, `data/` or `models/`; the last two are mounted. It writes the secrets Airflow
  needs to `.env` when they are missing. The code in the image belongs to root and only root
  can write to it: a task can write `data/`, `models/` and dbt's `target/` and `logs/`.

### 9.2 DAG `goallens_pipeline`

Triggered by hand, without parameters: the seasons come from `SCOPE`, as for Make. There is no
schedule, because the source commit is pinned and a scheduled run would never find anything new. One
run at a time (`max_active_runs = 1`). Only `extract` is retried, since it alone depends on the
network. The lock is held per command, so another command can run between two tasks; `score` and
`marts` then check which core build they read.

```text
extract                (manifest, diff, download changed files)
  → load_raw           (goallens load --trigger airflow: replace-by-match, drift detection)
  → transform          (goallens transform: dbt build of staging, core, features + their
                        tests; results recorded in meta.dq_results even when it fails)
  → score_shots        (goallens score: active model → ml.shot_predictions; without an active model
                        it only deletes predictions of shots that no longer exist)
  → build_marts        (goallens marts: dbt build of the marts + every test on marts or ml)
```

### 9.3 DAG `goallens_train`

Triggered by hand, one task:

```text
train                (goallens train: split, fit on the training partition, validation metrics,
                      register inactive)
```

Evaluating and activating a model are deliberate human steps, run outside Airflow on a machine with
the git repository: `goallens model evaluate <version>`, the only step that reads the test set, records
the commit of the code and so refuses to run in the image, which has no repository; then `goallens
model activate <version>`, possible only after the evaluation. The marts then need `make score marts` (or the next pipeline run). Load,
transform, score, marts, train, experiment, evaluate and activate share one advisory lock.

---

## 10. ML Methodology

The substance of v1.0 §4–§5 is retained. Changes: data comes from `features.shot_model_input`,
and the model is registered and batch-scored.

### 10.1 Prediction unit and target

One non-penalty, non-shootout shot. Target `is_goal` per §4.3.

### 10.2 Models

- **Model 0 — Baseline:** constant probability = training-set goal rate.
- **Model 1 — Logistic Regression (required):** scikit-learn `Pipeline` with numeric scaling and
  categorical one-hot encoding (`handle_unknown='ignore'`), fitted on training data only. Numeric
  inputs cannot be missing (tested), so nothing is imputed; a missing category becomes `'unknown'`.
  L2 penalty with `alpha = 1`, no class weights, no calibrator. The solver is `newton-cholesky` with
  `tol = 1e-8`, and a fit that does not converge is an error: total xG on the training set then
  equals its goals, and other machines get the same coefficients.
- **External benchmark:** `statsbomb_xg` evaluated on the same test shots. Not a model to beat at
  any cost — a reference for interpreting results.
- **Model 2 — Gradient boosting:** future (§17), after Model 1 is correct.

### 10.3 Feature allowlist

The allowlist is an explicit constant in code, with a test asserting that no §4.4 field appears in
it.

| Feature | Set | Source | Known at shot time | Missing handling |
|---|---|---|---|---|
| `distance_to_goal` | v1 | Python, from `x`, `y` | Yes | Row excluded if `has_valid_location` is false |
| `shot_angle` (radians, angle subtended by the posts) | v1 | Python | Yes | Same |
| `body_part` (foot / head / other) | v1 | staging | Yes | `'unknown'` category |
| `shot_type` (open play / free kick / other) | v1 | staging | Yes | `'unknown'` |
| `play_pattern` | v1 | staging | Yes | `'unknown'` |
| `under_pressure` | v1 | staging, absent → false | Yes | Not missing by construction (§4.2) |
| `first_time` | v1 | staging, absent → false | Yes | Same |
| `one_on_one` | experiment | staging, absent → false | Analyst-annotated situation | Compare with/without |
| `technique` | experiment | staging | Yes | `'unknown'` |
| `assist_type` | experiment | features (SQL) | Yes — the pass precedes the shot. `pass.goal_assist` is post-shot and never read | `'none'` |
| `score_diff_before_shot` | experiment | features (SQL window) | Yes — only earlier events | 0 at kick-off |

Each experiment feature is added to the set kept so far, in the order of the table, and kept only if
the one-sided 95% lower bound of the validation log loss reduction is above 0 (2,000 bootstrap
resamples of whole matches). The rule is fixed before the first run; `reports/experiments.md`
records the rejected ones too.

### 10.4 Penalties

In-game penalties are excluded from training. They receive a constant xG equal to the
training-set penalty conversion rate, recorded in the registry (`penalty_xg`). A shot without a valid
location has no usable features either, so it gets the training-set goal rate, Model 0
(`baseline_xg`). The dashboard shows xG
and **npxG** (non-penalty xG) separately.

### 10.5 Split

- Chronological by `match_date`. All shots of a match fall in one partition.
- Phase 1: training ends on the first date that completes 70% of the matches, validation on the
  first that completes 85%; the rest is test. No date is divided. Cutoffs are stored in
  `model_registry.split`.
- The test partition is used once, for final evaluation. Tuning, feature selection and any
  calibration use training/validation only: experiments and training read through a query that stops
  at the validation cutoff. `goallens model evaluate` refuses a version if any of its test matches
  was in the test set of another; `--reopen-test` overrides that and is recorded in the registry and
  the report, as is the git commit of the code (`src/` and `dbt/` must have no uncommitted change).
- The evaluated artifact is the one used: no refit on training + validation.
- Report shots, goals and goal rate per partition.
- Rolling-origin evaluation to show stability across the season: optional, not done in M4.
- Matches of leagues outside the training scope are the only clean test data left. No metric of the
  model is computed on them without the owner's decision; a leave-one-league-out check would open them
  all, so it is a future extension (§17).
- Training scope: `TRAIN_SCOPE`, separate from `SCOPE` (what is loaded). It is part of the model version, so
  loading more leagues neither changes the model nor stops `goallens train` from restoring it.
- Seed: `RANDOM_SEED` from config, recorded in the registry.

### 10.6 Class imbalance and calibration

As v1.0: no reliance on accuracy; class weighting only as an experiment (calibration side-effects
reported); reliability diagram on the test set; calibrator fitted on validation data only, if at
all.

### 10.7 Artifacts

- Artifact saved with joblib under `MODEL_DIR`, with its SHA-256 recorded in `ml.model_registry`
  alongside feature list, scope, split, metrics and package versions.
- The predictor refuses to load an artifact whose checksum, feature list, feature code version or
  scikit-learn version does not match its registry entry. The checksum is verified before the file is unpickled.
- `model_version` is `logreg-` + a hash of everything that decides the model: the raw input rows,
  targets, training penalties, feature list, parameters, cutoffs, scope, seed, package versions and
  `FEATURE_CODE_VERSION`. Computed distances and angles are left out: their last bit differs between
  CPUs.
- **Reproducible** means: training again on the same machine gives the same version and the same
  SHA-256; on another machine, the same version and the same metrics within 1e-6. If an artifact is
  lost, `goallens train` restores it. When its bytes differ from the registered checksum, the
  coefficients and the training log loss must agree with the registry within 1e-6; then the new
  checksum is stored and logged, otherwise the artifact is refused.

---

## 11. Evaluation Plan

Reported on the held-out test set, for baseline, Logistic Regression and the StatsBomb xG
benchmark:

| Metric | Purpose | Interpretation |
|---|---|---|
| Log loss | Probability quality | Lower is better |
| Brier score | Mean squared probability error | Lower is better |
| ROC-AUC | Discrimination | Higher is better; not a calibration metric |
| Reliability diagram | Calibration | Predicted ≈ observed per bin |
| Goal prevalence | Context | Reported per split |

Also: shots and goals per split; error analysis by distance band, angle band, body part and shot
type where sample sizes permit; bootstrap confidence intervals for log loss and Brier; limitations
and coverage. Output: `reports/evaluation.md` + figures, and metrics in `ml.model_registry`.

No arbitrary accuracy target. A credible result beats the baseline on a leakage-safe holdout and
has understood limitations.

---

## 12. Streamlit Dashboard

The dashboard reads `marts.*`, `ml.model_registry` and, for freshness and data quality,
`meta.pipeline_runs`, `meta.dq_results`, `meta.rejected_records` and `meta.schema_drift`, always
read-only and through `goallens.db.repository`. The `meta` tables are read directly because
`dq_results` is written after `dbt build`: a mart over it would always be one build late.

The interface is in English. Every page shows the StatsBomb attribution under its content. The menu has two
groups: *Football*, for readers, and *About the data*, which exposes the engineering work.

**Football**

1. **Home** — what GoalLens is in one sentence, with matches, shots and goals. Top scorers, best xG difference
   and biggest wins of one league at a time: never a ranking by xG across leagues. Coverage from
   `mart_coverage` (partial seasons flagged). States where the xG values come from and that they are model
   estimates.
2. **Leagues** — select a `full` competition-season; the others are listed as unavailable, with the reason. Three
   tabs. *Table*: the league table next to the rank by xG difference, in a short and a full form. *xG
   analysis*: scatter of xG for against xG against, goals − xG in attack and defence. *Compare leagues*: real
   results only (goals, shots, conversion, home advantage, points spread), no xG, because the
   model is measured on its own training season only and its error elsewhere is unknown.
3. **Clubs** — position, points, record and xG difference, goals against xG in attack and defence, rolling
   xG-difference trend, results, home/away and set-piece splits, shot maps for and against, main shooters. Only
   clubs allowed by §3.5 are selectable; a club of a `single_club` season has no position.
4. **Players** — goals, xG and non-penalty goals − xG, with minutes and shot count next to the name; shot map,
   per-90 values, biggest chances, all shots. Small samples are labelled as such; goals − xG is not presented as
   proof of finishing skill.
5. **Matches** — score, scorers and minutes; bars comparing xG, npxG, shots and StatsBomb's xG; biggest chances;
   shot map (goals vs non-goals, marker size = xG); shot table with model xG and StatsBomb xG.

**About the data**

6. **xG model** — opens with three conclusions: against the baseline, against StatsBomb's xG, and how few
   matches were measured. They are made from the registry entry, not written by hand: a comparison says "better" or "worse"
   only when the 95% interval of the difference leaves out zero. Then baseline vs model vs StatsBomb
   benchmark, reliability diagram, ROC curve, error analysis, training scope, split cutoffs, model version, use of the
   test set, and what the penalty rate does to goals − xG in the seasons the model learned from, never in others.
   Test metrics come from the registry only, never from the marts.
7. **Data quality** — opens with one status line from the latest builds in `meta.dq_results`: OK, not OK, not
   up to date, not finished, or not checked yet. Each warning follows in a sentence; a test makes sure that every
   dbt test of severity `warn` has one. Then freshness, latest loads, dbt results, rejected records by
   reason, schema drift, row counts and flagged rows.

A shot xG calculator, limited to the active model's features, stays an optional idea.

**Choices.** League, club, player and match are chosen in the same pickers on every football page. A choice stays when the
page changes and stands in the address, by id, so a link opens the same page. Names are found with and without
accents. Names in tables open the page of the club, player or match. Shots can be filtered by the three situations of
the mart (open play, set piece, penalty); the filter changes the map and the list of shots, never a total, and the
page says so. Minutes are written as in football (`66'`, `90+5'`).

**Phone.** At 390 pixels no page scrolls sideways and big numbers stand up to three in a row. Leagues opens with the
short table, so the points are in sight, and Home shows coverage as a list. Wider tables, such as the full league table,
scroll inside their own frame. A shot map shows the same part of the pitch at every width. Only the
browser knows the width: a small component reports it, and the page runs once more.

Club and league pages state that goals − xG over one season mixes finishing, goalkeeping and
chance, and does not by itself prove quality or luck.

The dashboard has a light and a dark theme. It follows the system, and the reader can choose in
Streamlit's menu. Chart colours come from one palette per theme (`app/components/theme.py`), checked for
contrast by a test. Streamlit does not rerun a page when its theme changes, so the same component
asks for one rerun when the background and the palette disagree. Neither the theme nor the width changes a number.

UX requirements: handle database and model errors; useful empty-state messages; explicit units and
definitions; cache reads keyed by the latest `meta.dq_results.id`, the latest load run and the state of the model
registry, so caches refresh after every load, build, training, evaluation and activation. Every page
warns when the latest build of either step (core, marts) failed, saying which tables were replaced
and which kept, when the marts are older than core, when a successful load is newer than the latest
build, and when the active model is not the one the marts use.

The xG in use is named by one function from `xg_source`. While it comes from a GoalLens model, every
page that shows it next to goals says what the model knows of the seasons shown. A season in its
training scope: the model has seen about 70% of it, so a total close to the goals scored proves nothing.
Any other season: the model has seen none of it, and its quality there has not been measured. A reader
can still add up goals and xG of such a league; that indirect look at clean test data is accepted, and
no decision about a model may be based on it.

Clubs and Leagues name the matches the source lacks (`mart_missing_matches`). Season pickers list
`full` seasons first.

---

## 13. Repository Structure

```text
goallens/
├── README.md
├── SPEC.md
├── Makefile
├── pyproject.toml
├── .env.example
├── .gitignore
├── docker-compose.yml              # services: db; profile "airflow": airflow-db + airflow services
├── docker/
│   └── airflow/Dockerfile          # Airflow image + a venv for goallens and one for dbt
├── alembic.ini
├── migrations/versions/            # meta, raw, ml schemas
├── docs/
│   ├── decisions/                  # ADRs (§5.4)
│   ├── articles/                   # published analysis, with the SQL behind its numbers
│   ├── img/                        # screenshots and figures of the README and the article
│   ├── modules/                    # one learning document per milestone, in Vietnamese (§15)
│   └── source_semantics.md         # §4, kept in sync with tests
├── src/goallens/
│   ├── config.py
│   ├── cli.py                      # single entry point: goallens <command>
│   ├── db/
│   │   ├── engine.py
│   │   └── repository.py           # read queries used by the dashboard
│   ├── extract.py                  # landing paths, HTTP + retries, diff
│   ├── load.py                     # run bookkeeping, lock, replace-by-match, COPY
│   ├── envelope.py                 # record-level validation
│   ├── drift.py                    # key paths, drift detection
│   ├── known_keys.json             # committed list of known key paths
│   ├── transform.py                # the two dbt builds and their results
│   └── ml/                         # needs the "ml" dependency group
│       ├── shot_features.py        # geometry + allowlist (shared by train and score)
│       ├── dataset.py              # queries, split by date
│       ├── train.py                # pipeline, model version
│       ├── experiment.py           # which optional features to keep
│       ├── metrics.py
│       ├── evaluate.py             # the only code that reads the test set
│       ├── report.py               # reports/evaluation.md
│       ├── registry.py             # registry entries and artifacts, activate
│       └── score.py                # batch scoring
├── dbt/goallens/
│   ├── dbt_project.yml
│   ├── profiles.yml                # reads env vars only
│   ├── models/{staging,core,features,marts}/
│   ├── tests/                      # singular tests (reconciliation, coverage)
│   └── macros/
├── airflow/dags/
│   ├── goallens_pipeline.py
│   └── goallens_train.py
├── app/
│   ├── streamlit_app.py
│   ├── components/                 # frame and tables, pickers, header, pitch, theme, phone, texts
│   ├── assets/                     # logos (§3.2)
│   └── views/                      # one file per page; not pages/, see streamlit_app.py
├── LICENSE                         # MIT for the code; lists what it does not cover
├── scripts/                        # run by hand: official league table → dbt seed; article figures
├── data/landing/                   # git-ignored
├── models/                         # git-ignored artifacts
├── reports/{figures/,experiments.md,evaluation.md}
└── tests/
    ├── fixtures/                   # synthetic StatsBomb-shaped JSON
    ├── unit/
    ├── integration/
    └── dags/
```

---

## 14. Configuration and Local Development

### 14.1 `.env.example` (placeholders only)

```dotenv
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=goallens
POSTGRES_USER=goallens
POSTGRES_PASSWORD=change_me

STATSBOMB_BASE_URL=https://raw.githubusercontent.com/statsbomb/open-data
STATSBOMB_COMMIT_SHA=4b73468fc5b0f1950f9f66fada70ad3a4f9327cb
# Comma-separated competition_id:season_id pairs
SCOPE=2:27
# The seasons the xG model learns from; part of the model version
TRAIN_SCOPE=2:27

DATA_ROOT=./data
MODEL_DIR=./models
RANDOM_SEED=42
```

`config.py` builds the SQLAlchemy URL from these variables. dbt's `profiles.yml` reads the same
variables via `env_var()`.

### 14.2 Commands (target interface; verify before documenting as final)

```bash
make setup         # install dependencies and git hooks, create .env
make up            # start PostgreSQL
make migrate       # alembic upgrade head
make extract       # goallens extract
make load          # goallens load
make transform     # goallens transform: dbt build of staging, core, features + meta.dq_results
make dbt-docs      # dbt docs generate and serve (lineage)
make score         # goallens score
make marts         # goallens marts: dbt build of the marts; they need the scores
make pipeline      # all of the above, in order
make train         # goallens train (registers an inactive model)
goallens model experiment              # try the optional features on validation
goallens model evaluate <version>      # test metrics, once
goallens model activate <version>      # then make score marts
make app           # streamlit run app/streamlit_app.py
make test          # pytest, including dbt build on fixtures in the <db>_test database
make test-dags     # the DAGs, with a real Airflow in a temporary environment
make airflow-up    # build the image from the last commit, start Airflow on localhost:8081
make airflow-down  # stop Airflow, keep its history
```

Python 3.12; dependencies declared in `pyproject.toml` (uv recommended); versions pinned in a lock
file.

---

## 15. Implementation Milestones

Every milestone also delivers `docs/modules/<nn>_<name>.md`: the problem, the technologies and
methods used, rejected alternatives, a reading order for the code, small experiments and
self-check questions. The documents are written after the milestone's code works, and are the
source material for HTML explainers used to study the project by reverse engineering.

### M0 — Foundation
**Deliverables:** repository skeleton, `pyproject.toml` + lock, Docker Compose with PostgreSQL,
Alembic initialised with empty `meta`/`raw`/`ml` schemas, Makefile, `.env.example`, pre-commit
(ruff), GitHub Actions running lint + pytest against a PostgreSQL service container.
**Acceptance:** a fresh clone runs `make up && make migrate && make test` successfully; CI is
green; no secrets committed.

### M1 — Extract and raw layer
**Deliverables:** extractor (manifest, diff, retries, checksums), loader (envelope validation,
replace-by-match, COPY), `meta` bookkeeping, drift detection, synthetic fixtures, CLI commands.
**Acceptance:** PL 2015/16 loads end to end; a second run downloads and changes nothing; a modified
fixture match fully replaces its events; every raw row traces to file + commit + run; counts of
matches, events, shots and goals are reported.

### M2 — Staging and core (dbt)
**Deliverables:** dbt project, staging and core models, schema YAML with descriptions, §8 tests,
`flagged_events`, `dq_results` capture, `docs/source_semantics.md`.
**Acceptance:** `dbt build` passes on fixtures and on PL 2015/16; reconciliation test passes or
every exception is explained; `dbt docs` lineage renders.

### M3 — Marts and dashboard v1 (no model yet)
**Deliverables:** `mart_coverage`, `mart_match_shots`, `mart_match_summary`, `mart_player_season`,
`mart_club_season`, `mart_club_match_trend`, `mart_league_table`, `mart_league_season` (with StatsBomb xG as the interim xG column, clearly labelled); Home, Matches,
Players, Clubs, Leagues (Premier League 2015/16) and Data quality pages.
**Acceptance:** the computed Premier League 2015/16 table matches the official final table;
filters query correct records; no source edits needed to change selection; empty
and error states handled. The project is a complete data product at this point.

### M4 — Features, models and batch scoring
**Deliverables:** `features.shot_model_input`, shared geometry module, split, baseline, Logistic
Regression, evaluation report, `ml.model_registry`, batch scoring, marts switched to the active
model, xG model page.
**Acceptance:** train/test matches disjoint (tested); preprocessing fitted on training only
(tested); log loss, Brier, ROC-AUC and reliability diagram reported for baseline, model and
StatsBomb benchmark; results reproducible from documented commands.

### M5 — Orchestration, incremental loads, scale
**Deliverables:** Airflow Compose profile and image; `goallens_pipeline` and `goallens_train` DAGs;
scope extended to the other 2015/16 leagues; cross-league comparison on the Leagues page; `fact_events` converted to an incremental model
(`delete+insert` on `match_id`) if full rebuilds become slow, with before/after timings.
**Acceptance:** DAGs pass integrity tests; adding a league is a configuration change only (below); a
rerun at the same commit is a no-op; the Bundesliga is classified `single_club` and does not appear in
league analysis.

*Configuration* means: `SCOPE`, which is in `.env` and so in no diff; seed rows (facts about a league:
teams, matches, tiebreak, official table, missing matches); a regenerated `known_keys.json`; and the
league's entry (revision, team names) in `scripts/fetch_official_table.py`. Adding a league changes no
`.sql`, nothing in `app/` and no `.py` in `src/`.

### M6 — Delivery
**Deliverables:** README (architecture diagram, setup, run, attribution, limitations), ADRs,
screenshots, a dark theme for the dashboard, a short English analysis article built on the club and
league marts (Leicester City 2015/16: chance quality or overperformance?), future-work section, and a
`dbt docs` snapshot: one static file attached to the GitHub release `v1.0`, not kept in git.
**Acceptance:** a developer reproduces extraction → dashboard from a clean machine using the
README alone.

---

## 16. Testing Strategy

| Layer | Tests |
|---|---|
| Unit (pytest) | distance/angle for known coordinates; target mapping incl. unknown outcomes; absent-flag → false; manifest diff logic; drift detection; feature allowlist excludes §4.4 fields; predictions finite and in `[0, 1]` |
| Integration (pytest + PostgreSQL) | load fixtures twice → identical state; changed match replaces stale events; mid-match failure rolls back; repository functions return expected columns; saved model reloads and reproduces a fixed prediction; predictor rejects a mismatched artifact |
| Data (dbt) | all §8 tests, on fixtures in CI and on real data in every run |
| ML | train/test match sets disjoint; preprocessing fitted only on training rows; evaluation returns expected metric keys |
| DAG | DAGs import without errors; expected task ids and dependencies; no top-level database calls |

Synthetic fixtures contain at least: two matches, a goal, a blocked shot, an in-game penalty, a
shootout (`period = 5`), an own goal, a shot without flags, a shot with an out-of-range location,
and an unknown JSON key (to exercise drift detection).

---

## 17. Future Extensions (only after M6)

1. Gradient boosting challenger, tuned on validation data only.
2. Freeze-frame features (defenders between shooter and goal, goalkeeper position).
3. 360 data for competitions that have it.
4. Calibration and uncertainty reporting.
5. FastAPI prediction service.
6. Champions League and recent-season analysis through a second, properly licensed data source,
   including entity matching of clubs and players across sources.
7. Expected points (xPts), simulated from shot-level xG.
8. International tournaments with complete data (World Cup 2018/2022, Euro 2020/2024).
9. Containerised deployment of the dashboard.
10. Leave-one-league-out check of the model. It uses up the other leagues as clean test data (§10.5).

---

## 18. Risks and Mitigations

| Risk | Mitigation |
|---|---|
| Source schema changes | Envelope validation, drift detection, pinned commit |
| Source corrections | `last_updated` + checksum diff, replace-by-match |
| Target mapping mistakes | `accepted_values` test, reconciliation test, documented semantics |
| Target leakage | Explicit allowlist + test, chronological match-level split |
| Alembic and dbt conflicting over objects | Schema ownership rule (§5.3) |
| Airflow and dbt dependency conflicts | Separate dbt virtual environment in the Airflow image |
| Laptop resources (Airflow adds about 0.9 GB of RAM; peak 1,353 MB, measured in M5) | Airflow in an optional Compose profile; pipeline also runs via Make |
| Disk usage (~1.2 GB JSON for Phase 1; ~5 GB for Phase 2) | Landing zone per commit; documented cleanup command |
| Slow transformations at Phase 2 scale | Measure first; incremental `fact_events`; indexes |
| Partial coverage misread as a full season | `coverage_class` gates club and league marts (§3.5); dashboard explains unavailable competitions |
| Poor calibration | Brier + reliability diagram; calibrate on validation only |
| Misleading player comparisons | Sample sizes shown, npxG, explicit caveats |
| Model artifact mismatch | Registry checksum + feature-list check at load time |
| Unclear data rights | Attribution per README; no redistribution of raw files |

---

## 19. Definition of Done

Checked in M6; the evidence is in [06_delivery.md](docs/modules/06_delivery.md#4-số-đo) and, for Airflow, in
[05_airflow_leagues.md](docs/modules/05_airflow_leagues.md).

- [x] Source, pinned commit, scope and usage terms documented; attribution shown.
- [x] Extraction and loading are idempotent, incremental and tested.
- [x] Every raw row traces to source file, commit and pipeline run.
- [x] dbt builds staging, core, features and marts; all error-severity tests pass.
- [x] Data-quality results, rejects and drift are stored and visible in the dashboard.
- [x] Airflow DAGs run the full pipeline and training; the pipeline also runs without Airflow.
- [x] Baseline and Logistic Regression evaluated on held-out matches against the StatsBomb benchmark.
- [x] Log loss, Brier, ROC-AUC and reliability diagram reported.
- [x] Leakage and split-integrity tests pass.
- [x] Predictions are batch-scored into PostgreSQL and served by the dashboard.
- [x] CI is green on a clean environment.
- [x] README covers setup, pipeline, training, dashboard, testing, limitations and next steps.
