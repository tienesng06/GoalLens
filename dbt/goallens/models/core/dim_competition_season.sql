-- One row per competition × season in competitions.json, with what is loaded and its
-- coverage_class (SPEC §3.5).
with matches as (
    select match_id, competition_id, season_id, home_team_id as team_id
    from {{ ref('stg_matches') }}
    union all
    select match_id, competition_id, season_id, away_team_id
    from {{ ref('stg_matches') }}
),

team_matches as (
    select competition_id, season_id, team_id, count(*) as matches
    from matches
    group by competition_id, season_id, team_id
),

loaded as (
    select
        m.competition_id,
        m.season_id,
        count(distinct m.match_id) as matches_loaded,
        count(distinct m.team_id) as teams_loaded
    from matches as m
    group by m.competition_id, m.season_id
),

per_season as (
    select
        l.competition_id,
        l.season_id,
        l.matches_loaded,
        l.teams_loaded,
        min(t.matches) as fewest_team_matches,
        bool_or(t.matches = l.matches_loaded) as one_club_in_every_match
    from loaded as l
    inner join team_matches as t using (competition_id, season_id)
    group by l.competition_id, l.season_id, l.matches_loaded, l.teams_loaded
)

select
    c.competition_id,
    c.season_id,
    c.competition_name,
    c.season_name,
    c.country_name,
    c.competition_gender,
    c.competition_youth,
    c.competition_international,
    coalesce(s.matches_loaded, 0) as matches_loaded,
    e.expected_matches,
    case
        when e.expected_matches is not null
            and s.matches_loaded >= 0.95 * e.expected_matches
            and s.teams_loaded >= e.teams
            and s.fewest_team_matches >= 0.9 * 2 * (e.teams - 1)
            then 'full'
        when s.one_club_in_every_match and s.matches_loaded >= 10 then 'single_club'
        when s.matches_loaded > 0 then 'sparse'
        else 'not_loaded'
    end as coverage_class
from {{ ref('stg_competitions') }} as c
left join per_season as s using (competition_id, season_id)
left join {{ ref('expected_season_matches') }} as e using (competition_id, season_id)
