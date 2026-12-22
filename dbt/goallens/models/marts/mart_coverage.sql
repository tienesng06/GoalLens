-- One row per competition × season in competitions.json, loaded or not: what is loaded, and the
-- coverage_class that decides which analyses are possible (SPEC §3.5).
with events as (
    select m.competition_id, m.season_id, count(*) as events
    from {{ ref('fact_events') }}
    inner join {{ ref('dim_match') }} as m using (match_id)
    group by m.competition_id, m.season_id
),

shots as (
    select m.competition_id, m.season_id, count(*) as shots,
        count(*) filter (where s.is_goal) as shot_goals
    from {{ ref('fact_shots') }} as s
    inner join {{ ref('dim_match') }} as m using (match_id)
    group by m.competition_id, m.season_id
),

own_goals as (
    select m.competition_id, m.season_id, count(*) as own_goals
    from {{ ref('fact_own_goals') }}
    inner join {{ ref('dim_match') }} as m using (match_id)
    group by m.competition_id, m.season_id
),

flagged as (
    select
        m.competition_id,
        m.season_id,
        count(*) filter (where f.reason_code = 'location_out_of_range' and f.type_name = 'Shot')
            as invalid_location_shots,
        count(*) filter (where f.reason_code = 'location_out_of_range')
            as invalid_location_events,
        count(*) filter (where f.reason_code = 'penalty_shootout') as shootout_shots
    from {{ ref('flagged_events') }} as f
    inner join {{ ref('dim_match') }} as m using (match_id)
    group by m.competition_id, m.season_id
)

select
    c.competition_id,
    c.season_id,
    c.competition_name,
    c.season_name,
    c.country_name,
    c.coverage_class,
    c.matches_loaded,
    c.expected_matches,
    c.expected_matches - c.matches_loaded as missing_matches,
    coalesce(e.events, 0) as events,
    coalesce(s.shots, 0) as shots,
    coalesce(s.shot_goals, 0) as shot_goals,
    coalesce(o.own_goals, 0) as own_goals,
    coalesce(s.shot_goals, 0) + coalesce(o.own_goals, 0) as goals,
    (coalesce(s.shot_goals, 0) + coalesce(o.own_goals, 0))::numeric
        / nullif(c.matches_loaded, 0) as goals_per_match,
    coalesce(f.invalid_location_shots, 0) as invalid_location_shots,
    coalesce(f.invalid_location_events, 0) as invalid_location_events,
    coalesce(f.shootout_shots, 0) as shootout_shots
from {{ ref('dim_competition_season') }} as c
left join events as e using (competition_id, season_id)
left join shots as s using (competition_id, season_id)
left join own_goals as o using (competition_id, season_id)
left join flagged as f using (competition_id, season_id)
