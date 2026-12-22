-- Every loaded match has events and a lineup for exactly its two teams.
with lineup_teams as (
    select match_id, count(distinct team_id) as teams
    from {{ ref('fact_player_appearances') }}
    group by match_id
),

event_counts as (
    select match_id, count(*) as events
    from {{ ref('fact_events') }}
    group by match_id
)

select m.match_id, coalesce(e.events, 0) as events, coalesce(l.teams, 0) as lineup_teams
from {{ ref('dim_match') }} as m
left join event_counts as e using (match_id)
left join lineup_teams as l using (match_id)
where coalesce(e.events, 0) = 0 or coalesce(l.teams, 0) <> 2
