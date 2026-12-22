-- SPEC §8.1 season totals, against core so the marts cannot agree only with themselves.
-- 1) Every club row equals its goals in dim_match and its xG in fact_shots, for and against.
-- 2) In a full season, goals for = goals against and xG for = xG against. A single_club season
--    has one club, so only check 1 applies.
-- M4: xg_for then holds the model's xG; compare it with ml.shot_predictions instead.
with sides as (
    select match_id, competition_id, season_id, home_team_id as team_id, home_score as goals_for,
        away_score as goals_against
    from {{ ref('dim_match') }}
    union all
    select match_id, competition_id, season_id, away_team_id, away_score, home_score
    from {{ ref('dim_match') }}
),

expected as (
    select
        s.competition_id,
        s.season_id,
        s.team_id,
        sum(s.goals_for) as goals_for,
        sum(s.goals_against) as goals_against,
        sum(x.xg_for) as xg_for,
        sum(x.xg_against) as xg_against
    from sides as s
    cross join lateral (
        select
            coalesce(sum(statsbomb_xg) filter (where team_id = s.team_id), 0) as xg_for,
            coalesce(sum(statsbomb_xg) filter (where team_id <> s.team_id), 0) as xg_against
        from {{ ref('fact_shots') }}
        where match_id = s.match_id
    ) as x
    group by s.competition_id, s.season_id, s.team_id
)

select 'club' as level, c.competition_id, c.season_id, c.team_id,
    c.goals_for, c.goals_against, c.xg_for, c.xg_against
from {{ ref('mart_club_season') }} as c
left join expected as e using (competition_id, season_id, team_id)
where (c.goals_for, c.goals_against, c.xg_for, c.xg_against)
    is distinct from (e.goals_for, e.goals_against, e.xg_for, e.xg_against)
union all
select 'season', c.competition_id, c.season_id, null,
    sum(c.goals_for), sum(c.goals_against), sum(c.xg_for), sum(c.xg_against)
from {{ ref('mart_club_season') }} as c
inner join {{ ref('dim_competition_season') }} as d using (competition_id, season_id)
where d.coverage_class = 'full'
group by c.competition_id, c.season_id
having sum(c.goals_for) <> sum(c.goals_against) or sum(c.xg_for) <> sum(c.xg_against)
