-- Teams from match records; a renamed team keeps its name from its latest match.
with teams as (
    select home_team_id as team_id, home_team_name as team_name,
        home_team_gender as team_gender, match_date, match_id
    from {{ ref('stg_matches') }}
    union all
    select away_team_id, away_team_name, away_team_gender, match_date, match_id
    from {{ ref('stg_matches') }}
)

select distinct on (team_id) team_id, team_name, team_gender
from teams
order by team_id, match_date desc, match_id desc
