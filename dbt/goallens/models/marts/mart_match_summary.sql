{{ config(post_hook='create index on {{ this }} (match_id)') }}
-- One row per match × team, with the opponent's numbers in *_against. goals is the official
-- score, own goals included; xG and shot_goals cover shots only.
with sides as (
    select match_id, home_team_id as team_id, away_team_id as opponent_team_id, true as is_home,
        home_score as goals, away_score as goals_against
    from {{ ref('dim_match') }}
    union all
    select match_id, away_team_id, home_team_id, false, away_score, home_score
    from {{ ref('dim_match') }}
),

shots as (
    select
        match_id,
        team_id,
        count(*) as shots,
        count(*) filter (where is_goal) as shot_goals,
        count(*) filter (where is_goal and not is_penalty) as np_goals,
        sum(xg) as xg,
        sum(xg) filter (where not is_penalty) as npxg,
        sum(statsbomb_xg) as statsbomb_xg,
        count(*) filter (where situation = 'set_piece') as set_piece_shots,
        count(*) filter (where situation = 'set_piece' and is_goal) as set_piece_goals,
        sum(xg) filter (where situation = 'set_piece') as set_piece_xg
    from {{ ref('mart_match_shots') }}
    group by match_id, team_id
),

own_goals as (
    select
        match_id,
        benefiting_team_id as team_id,
        count(*) as own_goals,
        jsonb_agg(
            jsonb_build_object('period', period, 'minute', minute) order by event_index
        ) as times
    from {{ ref('fact_own_goals') }}
    group by match_id, benefiting_team_id
)

{% set measures = ['shots', 'shot_goals', 'np_goals', 'xg', 'npxg', 'statsbomb_xg',
    'set_piece_shots', 'set_piece_goals', 'set_piece_xg'] %}
select
    s.match_id,
    m.competition_id,
    m.season_id,
    m.match_date,
    m.kick_off,
    m.match_week,
    s.team_id,
    t.team_name,
    s.opponent_team_id,
    o.team_name as opponent_name,
    s.is_home,
    s.goals,
    s.goals_against,
    case when s.goals > s.goals_against then 3 when s.goals = s.goals_against then 1 else 0 end
        as points,
    coalesce(og.own_goals, 0) as own_goals_for,
    coalesce(oga.own_goals, 0) as own_goals_against,
    coalesce(og.times, '[]') as own_goal_times_for
    {%- for measure in measures %},
    coalesce(f.{{ measure }}, 0) as {{ measure }},
    coalesce(a.{{ measure }}, 0) as {{ measure }}_against
    {%- endfor %}
from sides as s
inner join {{ ref('dim_match') }} as m using (match_id)
inner join {{ ref('dim_team') }} as t on t.team_id = s.team_id
inner join {{ ref('dim_team') }} as o on o.team_id = s.opponent_team_id
left join shots as f on f.match_id = s.match_id and f.team_id = s.team_id
left join shots as a on a.match_id = s.match_id and a.team_id = s.opponent_team_id
left join own_goals as og on og.match_id = s.match_id and og.team_id = s.team_id
left join own_goals as oga on oga.match_id = s.match_id and oga.team_id = s.opponent_team_id
