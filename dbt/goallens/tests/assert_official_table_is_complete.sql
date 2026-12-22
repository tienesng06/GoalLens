-- An empty seed would make assert_league_table_matches_official pass without comparing anything.
select count(*) as clubs
from {{ ref('official_league_tables') }}
where competition_id = 2 and season_id = 27
having count(*) <> 20
