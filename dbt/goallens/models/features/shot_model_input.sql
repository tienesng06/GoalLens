-- One row per shot the model can score: in-game, not a penalty, inside the pitch. Raw inputs only:
-- distance and angle are computed in Python (goallens.ml.shot_features), once for training and
-- scoring.
with goals as (
    select match_id, event_index, team_id from {{ ref('fact_shots') }} where is_goal
    union all
    select match_id, event_index, benefiting_team_id from {{ ref('fact_own_goals') }}
),

timeline as (
    select match_id, event_index, team_id, 1 as goal, null::uuid as shot_id from goals
    union all
    select match_id, event_index, team_id, 0, shot_id from {{ ref('fact_shots') }}
),

-- The home team's lead before each event. range, not rows: a goal and its own shot share an
-- event_index, so neither may count for the other.
score as (
    select
        t.shot_id,
        case when t.team_id = m.home_team_id then 1 else -1 end * coalesce(
            sum(case when t.team_id = m.home_team_id then t.goal else -t.goal end) over (
                partition by t.match_id order by t.event_index
                range between unbounded preceding and 1 preceding
            ), 0
        )::int as score_diff_before_shot
    from timeline as t
    inner join {{ ref('dim_match') }} as m using (match_id)
)

select
    s.shot_id,
    s.match_id,
    m.match_date,
    m.competition_id,
    m.season_id,
    s.x,
    s.y,
    case s.body_part
        when 'Left Foot' then 'foot' when 'Right Foot' then 'foot' when 'Head' then 'head'
        else 'other'
    end as body_part,
    case s.shot_type
        when 'Open Play' then 'open_play' when 'Free Kick' then 'free_kick' else 'other'
    end as shot_type,
    s.play_pattern,
    s.under_pressure,
    s.first_time,
    s.one_on_one,
    s.technique,
    case
        when p.pass_id is null then 'none'
        when p.is_through_ball then 'through_ball'
        when p.is_cut_back then 'cut_back'
        when p.pass_type in ('Corner', 'Free Kick') then 'set_piece'
        when p.is_cross then 'cross'
        else 'pass'
    end as assist_type,
    d.score_diff_before_shot,
    s.is_goal
from {{ ref('fact_shots') }} as s
inner join {{ ref('dim_match') }} as m using (match_id)
inner join score as d using (shot_id)
left join {{ ref('stg_passes') }} as p on p.pass_id = s.key_pass_id
-- Filtered last: goals from penalties and from outside the pitch still change the score.
where not s.is_penalty and s.has_valid_location
