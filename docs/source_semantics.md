# StatsBomb source semantics

Rules for reading the StatsBomb open data, and where each one is applied. SPEC §4 states the
rules; this file adds the traps measured on Premier League 2015/16 at the pinned commit
(`4b73468`). Every rule here has a dbt test or a pytest case.

## Coordinates

- The pitch is 120 × 80. The acting team always attacks towards `x = 120`; the goal centre is
  `(120, 40)`, posts at `(120, 36)` and `(120, 44)`.
- Valid locations: `0 ≤ x ≤ 120`, `0 ≤ y ≤ 80`. PL 2015/16 has 3 out-of-range events: one shot
  (`538f0ed8-576f-420c-adab-09e8c97c34b4`, match 3754162, `[120.2, 1.0]`, a corner kick scored
  directly) and two passes (`[120.7, 0.7]`, `[120.9, 2.8]`). Every shot has a location; 8,077
  events have none, which is normal for their types.
- Out-of-range rows are **kept** in `core.fact_events` and `core.fact_shots` with
  `has_valid_location = false`, and listed in `core.flagged_events` with reason
  `location_out_of_range`. The shot still counts for the score. Training data (M4) excludes it.

## Absent flags mean false

Boolean flags (`under_pressure`, `shot.first_time`, `shot.one_on_one`, `shot.aerial_won`, ...)
are omitted when false; when present they are always `true`. Staging maps absence to `false`
with `coalesce(..., false)`, and every flag column has a `not_null` test.

## Shots, goals and the score

- A shot is an event with `type.name = 'Shot'`; `is_goal` iff `shot.outcome.name = 'Goal'`.
  Outcomes and shot types are checked with `accepted_values`, so an unknown value fails the build
  instead of mapping to "no goal". PL shot types: Open Play 9,415, Free Kick 401, Penalty 91,
  Corner 1 (`Kick Off` is also accepted).
- Shootout shots (`period = 5`) are not in `fact_shots`; they are listed in `flagged_events` with
  reason `penalty_shootout`. PL 2015/16 has none.
- `play_pattern` says how the **possession** began, not the shot: a shot several passes after a
  corner is still `From Corner`. All 401 direct free kicks are `From Free Kick`; all 91 penalties
  are `Other`. The marts call `From Corner` and `From Free Kick` set pieces (3,499 PL shots, 35%).
- Own goals are separate events: `Own Goal For` (team = the team credited) and its twin
  `Own Goal Against`. They are in `fact_own_goals`.
- For every match and team: score = goals from shots in periods 1-4 + own goals in its favour
  (`assert_score_reconciles`). PL 2015/16: 760 of 760 match-team pairs reconcile.

## Time: use timestamp, not minute

- `timestamp` is the time since the start of the **period**. `minute` restarts at 45 in period 2,
  so it overlaps period 1's added time and cannot be subtracted across periods.
- A period lasts until the latest `Half End` timestamp of the two teams. PL 2015/16: period 1
  lasts 44.6-54.3 minutes (mean 47.05), period 2 46.2-56.2 (mean 49.36); a match 93.0-103.4
  (mean 96.41).
- 13 periods have events timed after `Half End`. Their times are clamped to the period's end.

## Lineups are not reliable for starters or for leaving times

- The source escapes apostrophes as `''` in some lineup files (`N''Golo Kanté` in 36 matches,
  `N'Golo Kanté` in 1). Staging replaces `''` with `'`.
- Starters: the first position spell's `start_reason = 'Starting XI'` gives 8,349 starters, because
  Swansea City's 11 starters in match 3754047 have "Tactical Shift" there; the `Starting XI`
  event gives 8,360 = 760 × 11. `is_starter` uses the event.
- Dismissals: 59 (29 Red Card and 25 Second Yellow in `foul_committed.card`, 5 Red Card in
  `bad_behaviour.card`). 58 of them still end with `to = NULL`, "Final Whistle" in lineups.
- Position spells can have inverted periods (3 in match 3754217, e.g. `from_period 2`,
  `to_period 1`), and `from`/`to` use the restarting minute clock.
- So minutes come from events (see `docs/modules/02_staging_core.md`). Lineups are still the list
  of players in the squad: 3,209 of 13,678 rows have no position spell (unused substitutes).
  Minutes are > 0 exactly for the rows with a position spell, which cross-checks the two sources.

## Players and teams

- A player's name, nickname or country can differ between matches. 5 players have two names in
  the raw lineups; after the `''` repair one remains ("Fernando Luiz Rosa" 34 times, "Roza" once).
  2 players have two countries. `dim_player` takes the most frequent value, then the latest
  match's, then the alphabetically first.
- 15 players are in lineups of two teams, 11 played for both. The team of an appearance is in
  `fact_player_appearances.team_id`; `dim_player` has no team.
