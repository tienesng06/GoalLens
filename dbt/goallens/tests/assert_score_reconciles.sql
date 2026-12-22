-- SPEC §4.3: for every match and team, the score equals goals from in-game shots (periods 1-4)
-- plus own goals in the team's favour.
with sides as (
    select match_id, home_team_id as team_id, home_score as score from {{ ref('dim_match') }}
    union all
    select match_id, away_team_id, away_score from {{ ref('dim_match') }}
),

shot_goals as (
    select match_id, team_id, count(*) as goals
    from {{ ref('fact_shots') }}
    where is_goal
    group by match_id, team_id
),

own_goals as (
    select match_id, benefiting_team_id as team_id, count(*) as goals
    from {{ ref('fact_own_goals') }}
    group by match_id, benefiting_team_id
)

select s.match_id, s.team_id, s.score, coalesce(g.goals, 0) as shot_goals,
    coalesce(o.goals, 0) as own_goals
from sides as s
left join shot_goals as g using (match_id, team_id)
left join own_goals as o using (match_id, team_id)
where s.score <> coalesce(g.goals, 0) + coalesce(o.goals, 0)
