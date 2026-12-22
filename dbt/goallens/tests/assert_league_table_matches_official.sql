-- Every column of the official final table, for each full season that has one in the seed.
with official as (
    select o.*
    from {{ ref('official_league_tables') }} as o
    inner join {{ ref('dim_competition_season') }} as c using (competition_id, season_id)
    where c.coverage_class = 'full'
),

computed as (
    select *
    from {{ ref('mart_league_table') }}
    where (competition_id, season_id) in (select competition_id, season_id from official)
)

select competition_id, season_id, team_id, o.team_name as official_name, c.team_name,
    o.rank as official_rank, c.rank, o.points as official_points, c.points
from official as o
full join computed as c using (competition_id, season_id, team_id)
where (o.rank, o.played, o.won, o.drawn, o.lost, o.goals_for, o.goals_against, o.points)
    is distinct from
    (c.rank, c.played, c.won, c.drawn, c.lost, c.goals_for, c.goals_against, c.points)
