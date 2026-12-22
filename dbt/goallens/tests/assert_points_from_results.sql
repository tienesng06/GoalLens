-- SPEC §8.1: each club's record and points derive from its match results in dim_match.
with results as (
    select competition_id, season_id, home_team_id as team_id, home_score as gf, away_score as ga
    from {{ ref('dim_match') }}
    union all
    select competition_id, season_id, away_team_id, away_score, home_score
    from {{ ref('dim_match') }}
),

expected as (
    select
        competition_id,
        season_id,
        team_id,
        count(*) as played,
        count(*) filter (where gf > ga) as won,
        count(*) filter (where gf = ga) as drawn,
        count(*) filter (where gf < ga) as lost
    from results
    group by competition_id, season_id, team_id
)

select t.competition_id, t.season_id, t.team_id, t.played, t.won, t.drawn, t.lost, t.points
from {{ ref('mart_league_table') }} as t
left join expected as e using (competition_id, season_id, team_id)
where (t.played, t.won, t.drawn, t.lost, t.points)
    is distinct from (e.played, e.won, e.drawn, e.lost, 3 * e.won + e.drawn)
