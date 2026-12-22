-- Players in each team's "Starting XI" event. Lineups are not used for starters: one team in
-- PL 2015/16 has no starter there (docs/source_semantics.md).
select
    e.match_id,
    e.event_index,
    (e.payload -> 'team' ->> 'id')::int as team_id,
    (p -> 'player' ->> 'id')::int as player_id,
    p -> 'position' ->> 'name' as position_name
from {{ source('raw', 'events') }} as e
cross join lateral jsonb_array_elements(e.payload -> 'tactics' -> 'lineup') as p
where e.payload -> 'type' ->> 'name' = 'Starting XI'
