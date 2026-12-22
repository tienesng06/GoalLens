-- Without a table for every club assert_league_table_matches_official would compare nothing, or less
-- than the whole season, and pass.
select c.competition_id, c.season_id, count(o.team_id) as clubs
from {{ ref('dim_competition_season') }} as c
inner join {{ ref('expected_season_matches') }} as e using (competition_id, season_id)
left join {{ ref('official_league_tables') }} as o using (competition_id, season_id)
where c.coverage_class = 'full'
group by c.competition_id, c.season_id, e.teams
having count(o.team_id) <> e.teams
