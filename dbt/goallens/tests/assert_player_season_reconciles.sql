-- No shot, goal, xG or second is lost or counted twice between core and mart_player_season.
-- M4: xg then holds the model's xG; compare it with ml.shot_predictions instead.
with mart as (
    select competition_id, season_id, sum(shots) as shots, sum(goals) as goals, sum(xg) as xg,
        sum(seconds_played) as seconds
    from {{ ref('mart_player_season') }}
    group by competition_id, season_id
),

shots as (
    select m.competition_id, m.season_id, count(*) as shots,
        count(*) filter (where s.is_goal) as goals, sum(s.statsbomb_xg) as xg
    from {{ ref('fact_shots') }} as s
    inner join {{ ref('dim_match') }} as m using (match_id)
    group by m.competition_id, m.season_id
),

minutes as (
    select m.competition_id, m.season_id, sum(a.seconds_played) as seconds
    from {{ ref('fact_player_appearances') }} as a
    inner join {{ ref('dim_match') }} as m using (match_id)
    group by m.competition_id, m.season_id
)

select competition_id, season_id, p.shots, s.shots as core_shots, p.goals, s.goals as core_goals,
    p.xg, s.xg as core_xg, p.seconds, n.seconds as core_seconds
from mart as p
full join shots as s using (competition_id, season_id)
full join minutes as n using (competition_id, season_id)
where (p.shots, p.goals, p.xg, p.seconds) is distinct from (s.shots, s.goals, s.xg, n.seconds)
