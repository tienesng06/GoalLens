-- Each team has exactly 11 starters in each match.
select match_id, team_id, count(*) filter (where is_starter) as starters
from {{ ref('fact_player_appearances') }}
group by match_id, team_id
having count(*) filter (where is_starter) <> 11
