select
    match_id,
    competition_id,
    season_id,
    (payload ->> 'match_date')::date as match_date,
    (payload ->> 'kick_off')::time as kick_off,
    (payload ->> 'match_week')::int as match_week,
    payload -> 'competition_stage' ->> 'name' as competition_stage,
    (payload -> 'home_team' ->> 'home_team_id')::int as home_team_id,
    payload -> 'home_team' ->> 'home_team_name' as home_team_name,
    payload -> 'home_team' ->> 'home_team_gender' as home_team_gender,
    (payload -> 'away_team' ->> 'away_team_id')::int as away_team_id,
    payload -> 'away_team' ->> 'away_team_name' as away_team_name,
    payload -> 'away_team' ->> 'away_team_gender' as away_team_gender,
    (payload ->> 'home_score')::int as home_score,
    (payload ->> 'away_score')::int as away_score,
    payload -> 'metadata' ->> 'data_version' as data_version,
    last_updated
from {{ source('raw', 'matches') }}
