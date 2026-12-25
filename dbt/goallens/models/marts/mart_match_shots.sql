{{ config(post_hook=[
    'create index on {{ this }} (match_id)',
    'create index on {{ this }} (competition_id, season_id)',
]) }}
-- One row per in-game shot. The only place that defines xg and situation: every other mart
-- aggregates this one. With an active model all xG is that model's; a missing prediction is NULL and
-- fails the build, never StatsBomb's value.
with active as (
    select model_version from {{ source('ml', 'model_registry') }} where is_active
)

select
    s.shot_id,
    s.match_id,
    m.competition_id,
    m.season_id,
    m.match_date,
    s.team_id,
    t.team_name,
    o.team_id as opponent_team_id,
    o.team_name as opponent_name,
    s.team_id = m.home_team_id as is_home,
    s.player_id,
    l.player_name,
    l.player_nickname,
    s.event_index,
    s.period,
    s.minute,
    s.second,
    s.x,
    s.y,
    s.has_valid_location,
    s.body_part,
    s.shot_type,
    s.play_pattern,
    case
        when s.is_penalty then 'penalty'
        when s.play_pattern in ('From Corner', 'From Free Kick') then 'set_piece'
        else 'open_play'
    end as situation,
    s.is_penalty,
    s.is_goal,
    s.outcome_name,
    case when a.model_version is null then s.statsbomb_xg else p.predicted_xg end as xg,
    coalesce(a.model_version, 'statsbomb') as xg_source,
    case when a.model_version is null then 'statsbomb' else p.method end as xg_method,
    s.statsbomb_xg
from {{ ref('fact_shots') }} as s
inner join {{ ref('dim_match') }} as m using (match_id)
inner join {{ ref('dim_team') }} as t on t.team_id = s.team_id
inner join {{ ref('dim_team') }} as o
    on o.team_id = case when s.team_id = m.home_team_id then m.away_team_id else m.home_team_id end
inner join {{ ref('dim_player') }} as l on l.player_id = s.player_id
left join active as a on true
left join {{ source('ml', 'shot_predictions') }} as p
    on p.shot_id = s.shot_id and p.model_version = a.model_version
