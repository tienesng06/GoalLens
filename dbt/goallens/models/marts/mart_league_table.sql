-- League table of each full competition-season, next to the ranking by xG difference. Clubs equal
-- on points, goal difference and goals scored share a rank. That is the Premier League's rule:
-- check each other league's rule before trusting its ranks (some use head-to-head).
select
    t.competition_id,
    t.season_id,
    t.team_id,
    t.team_name,
    rank() over by_results as rank,
    t.matches as played,
    t.wins as won,
    t.draws as drawn,
    t.losses as lost,
    t.goals_for,
    t.goals_against,
    t.goal_difference,
    t.points,
    t.xg_for,
    t.xg_against,
    t.xg_difference,
    rank() over by_xg_difference as rank_xg_difference,
    rank() over by_xg_difference - rank() over by_results as rank_gap
from {{ ref('mart_club_season') }} as t
inner join {{ ref('dim_competition_season') }} as c using (competition_id, season_id)
where c.coverage_class = 'full'
window
    by_results as (
        partition by t.competition_id, t.season_id
        order by t.points desc, t.goal_difference desc, t.goals_for desc
    ),
    by_xg_difference as (
        partition by t.competition_id, t.season_id order by t.xg_difference desc
    )
