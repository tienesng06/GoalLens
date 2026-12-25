-- What the match page lists under the score: for every match and team, the goals in mart_match_shots
-- plus the own goals with a time add up to the official score.
select s.match_id, s.team_id, s.goals, count(g.shot_id) as scored,
    jsonb_array_length(s.own_goal_times_for) as own_goals
from {{ ref('mart_match_summary') }} as s
left join {{ ref('mart_match_shots') }} as g
    on g.match_id = s.match_id and g.team_id = s.team_id and g.is_goal
group by s.match_id, s.team_id, s.goals, s.own_goal_times_for
having s.goals <> count(g.shot_id) + jsonb_array_length(s.own_goal_times_for)
