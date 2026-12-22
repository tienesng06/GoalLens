{{ config(severity='warn') }}
-- A loaded season without a row in expected_season_matches can never be `full`. Seasons where
-- one club plays every match are single-club and need no row.
with sides as (
    select competition_id, season_id, match_id, home_team_id as team_id
    from {{ ref('dim_match') }}
    union all
    select competition_id, season_id, match_id, away_team_id
    from {{ ref('dim_match') }}
),

seasons as (
    select competition_id, season_id, count(distinct match_id) as matches
    from sides
    group by competition_id, season_id
),

club_in_every_match as (
    select distinct s.competition_id, s.season_id
    from sides as s
    inner join seasons as n using (competition_id, season_id)
    group by s.competition_id, s.season_id, s.team_id, n.matches
    having count(*) = n.matches
)

select n.competition_id, n.season_id, n.matches
from seasons as n
left join {{ ref('expected_season_matches') }} as e using (competition_id, season_id)
left join club_in_every_match as c using (competition_id, season_id)
where e.competition_id is null and c.competition_id is null
