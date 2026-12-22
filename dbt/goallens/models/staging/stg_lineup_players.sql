-- One row per player named in a team's lineup for a match. The source escapes apostrophes as ''
-- in some files ("N''Golo Kanté"), so names are repaired here.
select
    l.match_id,
    l.team_id,
    (p ->> 'player_id')::int as player_id,
    replace(p ->> 'player_name', '''''', '''') as player_name,
    replace(p ->> 'player_nickname', '''''', '''') as player_nickname,
    replace(p -> 'country' ->> 'name', '''''', '''') as country_name,
    (p ->> 'jersey_number')::int as jersey_number,
    jsonb_array_length(coalesce(p -> 'positions', '[]')) > 0 as has_positions
from {{ source('raw', 'lineups') }} as l
cross join lateral jsonb_array_elements(l.payload -> 'lineup') as p
