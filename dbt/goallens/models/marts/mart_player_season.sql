{{ config(post_hook='create index on {{ this }} (competition_id, season_id)') }}
-- One row per player × team × competition-season, for players who came on. A player who played for
-- two teams has two rows. Nothing is rounded; per-90 values use the exact seconds on the pitch.
with minutes as (
    select
        m.competition_id,
        m.season_id,
        a.team_id,
        a.player_id,
        count(*) as appearances,
        count(*) filter (where a.is_starter) as starts,
        sum(a.seconds_played) as seconds_played
    from {{ ref('fact_player_appearances') }} as a
    inner join {{ ref('dim_match') }} as m using (match_id)
    where a.appeared
    group by m.competition_id, m.season_id, a.team_id, a.player_id
    having sum(a.seconds_played) > 0
),

shots as (
    select
        competition_id,
        season_id,
        team_id,
        player_id,
        count(*) as shots,
        count(*) filter (where is_goal) as goals,
        count(*) filter (where is_goal and not is_penalty) as np_goals,
        count(*) filter (where is_goal and is_penalty) as penalty_goals,
        sum(xg) as xg,
        coalesce(sum(xg) filter (where not is_penalty), 0) as npxg
    from {{ ref('mart_match_shots') }}
    group by competition_id, season_id, team_id, player_id
),

totals as (
    select
        n.*,
        coalesce(s.shots, 0) as shots,
        coalesce(s.goals, 0) as goals,
        coalesce(s.np_goals, 0) as np_goals,
        coalesce(s.penalty_goals, 0) as penalty_goals,
        coalesce(s.xg, 0) as xg,
        coalesce(s.npxg, 0) as npxg
    from minutes as n
    left join shots as s using (competition_id, season_id, team_id, player_id)
)

select
    n.competition_id,
    n.season_id,
    n.team_id,
    t.team_name,
    n.player_id,
    p.player_name,
    n.appearances,
    n.starts,
    n.seconds_played,
    n.seconds_played / 60 as minutes_played,
    n.shots,
    n.goals,
    n.np_goals,
    n.penalty_goals,
    n.xg,
    n.npxg,
    n.goals - n.xg as goals_minus_xg,
    n.np_goals - n.npxg as np_goals_minus_npxg,
    n.xg / nullif(n.shots, 0) as xg_per_shot
    {%- for measure in ['shots', 'goals', 'np_goals', 'xg', 'npxg'] %},
    n.{{ measure }} * 5400 / nullif(n.seconds_played, 0) as {{ measure }}_p90
    {%- endfor %},
    n.seconds_played < 60 * {{ var('player_min_minutes') }} as small_sample,
    count(*) over (partition by n.competition_id, n.season_id, n.player_id) as teams_in_season
from totals as n
inner join {{ ref('dim_team') }} as t using (team_id)
inner join {{ ref('dim_player') }} as p using (player_id)
