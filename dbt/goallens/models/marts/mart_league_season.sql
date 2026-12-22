-- One row per full competition-season: averages per match (both teams together), home advantage
-- and how far apart the clubs finished.
with full_seasons as (
    -- Filtered before the sums: a single_club season can have no home or no away match.
    select competition_id, season_id, competition_name, season_name
    from {{ ref('dim_competition_season') }}
    where coverage_class = 'full'
),

matches as (
    select
        competition_id,
        season_id,
        count(*) as matches,
        sum(goals + goals_against) as goals,
        sum(shot_goals + shot_goals_against) as shot_goals,
        sum(shots + shots_against) as shots,
        sum(xg + xg_against) as xg,
        avg((points = 3)::int) as home_win_rate,
        avg((points = 1)::int) as draw_rate,
        avg((points = 0)::int) as away_win_rate
    from {{ ref('mart_match_summary') }}
    inner join full_seasons using (competition_id, season_id)
    where is_home
    group by competition_id, season_id
),

clubs as (
    select
        competition_id,
        season_id,
        sum(home_points)::numeric / sum(home_matches) - sum(away_points)::numeric / sum(away_matches)
            as home_advantage,
        max(points) - min(points) as points_spread,
        stddev_pop(points) as points_stddev
    from {{ ref('mart_club_season') }}
    inner join full_seasons using (competition_id, season_id)
    group by competition_id, season_id
)

select
    m.competition_id,
    m.season_id,
    c.competition_name,
    c.season_name,
    m.matches,
    m.goals,
    m.goals::numeric / m.matches as goals_per_match,
    m.shots::numeric / m.matches as shots_per_match,
    m.xg / m.matches as xg_per_match,
    m.shot_goals::numeric / nullif(m.shots, 0) as conversion_rate,
    m.xg / nullif(m.shots, 0) as xg_per_shot,
    m.home_win_rate,
    m.draw_rate,
    m.away_win_rate,
    b.home_advantage,
    b.points_spread,
    b.points_stddev
from matches as m
inner join clubs as b using (competition_id, season_id)
inner join full_seasons as c using (competition_id, season_id)
