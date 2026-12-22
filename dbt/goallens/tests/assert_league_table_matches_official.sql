-- Every column of the official final table equals the computed one, for each full season. Matches the
-- source lacks are added from the seed missing_matches first. Only then is rank left out: the
-- computed rank is that of the matches we have.
with full_seasons as (
    select competition_id, season_id
    from {{ ref('dim_competition_season') }}
    where coverage_class = 'full'
),

missing as (
    select competition_id, season_id, team_id,
        count(*) as played,
        count(*) filter (where gf > ga) as won,
        count(*) filter (where gf = ga) as drawn,
        count(*) filter (where gf < ga) as lost,
        sum(gf) as goals_for,
        sum(ga) as goals_against
    from (
        select competition_id, season_id, home_team_id as team_id, home_score as gf,
            away_score as ga
        from {{ ref('missing_matches') }}
        union all
        select competition_id, season_id, away_team_id, away_score, home_score
        from {{ ref('missing_matches') }}
    ) as sides
    group by competition_id, season_id, team_id
),

official as (
    select o.*
    from {{ ref('official_league_tables') }} as o
    inner join full_seasons using (competition_id, season_id)
),

computed as (
    select t.competition_id, t.season_id, t.team_id, t.team_name,
        case when (t.competition_id, t.season_id) in (
            select competition_id, season_id from missing
        ) then null else t.rank end as rank,
        t.played + coalesce(m.played, 0) as played,
        t.won + coalesce(m.won, 0) as won,
        t.drawn + coalesce(m.drawn, 0) as drawn,
        t.lost + coalesce(m.lost, 0) as lost,
        t.goals_for + coalesce(m.goals_for, 0) as goals_for,
        t.goals_against + coalesce(m.goals_against, 0) as goals_against,
        t.points + coalesce(3 * m.won + m.drawn, 0) as points
    from {{ ref('mart_league_table') }} as t
    left join missing as m using (competition_id, season_id, team_id)
)

select competition_id, season_id, team_id, o.team_name as official_name, c.team_name,
    o.rank as official_rank, c.rank, o.points as official_points, c.points
from official as o
full join computed as c using (competition_id, season_id, team_id)
where (coalesce(c.rank, o.rank), c.played, c.won, c.drawn, c.lost, c.goals_for, c.goals_against,
        c.points)
    is distinct from
    (o.rank, o.played, o.won, o.drawn, o.lost, o.goals_for, o.goals_against, o.points)
