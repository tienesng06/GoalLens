-- League table of each full competition-season, next to the ranking by xG difference. Clubs level on
-- points are separated by the season's tiebreak (seed expected_season_matches); clubs level on
-- everything share a rank.
with clubs as (
    select t.*, e.tiebreak
    from {{ ref('mart_club_season') }} as t
    inner join {{ ref('dim_competition_season') }} as c using (competition_id, season_id)
    left join {{ ref('expected_season_matches') }} as e using (competition_id, season_id)
    where c.coverage_class = 'full'
),

-- The matches between the clubs level on points, all of them together. No row for a club that is
-- level with nobody, or where head-to-head is not the rule.
head_to_head as (
    select
        c.competition_id,
        c.season_id,
        c.team_id,
        sum(m.points) as points,
        sum(m.goals - m.goals_against) as goal_difference
    from clubs as c
    inner join clubs as o using (competition_id, season_id, points)
    inner join {{ ref('mart_match_summary') }} as m
        on m.competition_id = c.competition_id and m.season_id = c.season_id
        and m.team_id = c.team_id and m.opponent_team_id = o.team_id
    where c.tiebreak = 'head_to_head'
    group by c.competition_id, c.season_id, c.team_id
)

select
    t.competition_id,
    t.season_id,
    t.team_id,
    t.team_name,
    t.tiebreak,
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
from clubs as t
left join head_to_head as h using (competition_id, season_id, team_id)
window
    by_results as (
        partition by t.competition_id, t.season_id
        order by t.points desc, coalesce(h.points, 0) desc, coalesce(h.goal_difference, 0) desc,
            t.goal_difference desc, t.goals_for desc
    ),
    by_xg_difference as (
        partition by t.competition_id, t.season_id order by t.xg_difference desc
    )
