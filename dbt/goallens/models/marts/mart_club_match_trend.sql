{{ config(post_hook='create index on {{ this }} (competition_id, season_id)') }}
-- One row per club × match in date order, for the clubs of mart_club_season.
-- rolling5_xg_difference is NULL until the club has played 5 matches.
select
    m.competition_id,
    m.season_id,
    m.team_id,
    m.team_name,
    m.match_id,
    m.match_date,
    row_number() over season_so_far as match_number,
    m.opponent_team_id,
    m.opponent_name,
    m.is_home,
    m.goals,
    m.goals_against,
    m.points,
    sum(m.points) over season_so_far as cumulative_points,
    m.xg as xg_for,
    m.xg_against,
    m.xg - m.xg_against as xg_difference,
    case when row_number() over season_so_far >= 5 then
        avg(m.xg - m.xg_against) over (season rows between 4 preceding and current row)
    end as rolling5_xg_difference
from {{ ref('mart_match_summary') }} as m
inner join {{ ref('mart_club_season') }} as c using (competition_id, season_id, team_id)
window
    season as (
        partition by m.competition_id, m.season_id, m.team_id
        order by m.match_date, m.kick_off, m.match_id
    ),
    season_so_far as (season rows between unbounded preceding and current row)
