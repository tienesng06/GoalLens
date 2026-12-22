-- Columns common to every event. period_seconds is the time since the period started: the
-- source's minute restarts at 45 in period 2, so time arithmetic uses timestamp instead.
select
    event_id,
    match_id,
    event_index,
    (payload ->> 'period')::int as period,
    extract(epoch from (payload ->> 'timestamp')::interval)::numeric(8, 3) as period_seconds,
    (payload ->> 'minute')::int as minute,
    (payload ->> 'second')::int as second,
    payload -> 'type' ->> 'name' as type_name,
    (payload -> 'team' ->> 'id')::int as team_id,
    (payload -> 'player' ->> 'id')::int as player_id,
    (payload ->> 'possession')::int as possession,
    (payload -> 'possession_team' ->> 'id')::int as possession_team_id,
    payload -> 'play_pattern' ->> 'name' as play_pattern,
    (payload -> 'location' ->> 0)::numeric as x,
    (payload -> 'location' ->> 1)::numeric as y,
    coalesce((payload ->> 'under_pressure')::boolean, false) as under_pressure,
    coalesce(
        payload -> 'foul_committed' -> 'card' ->> 'name',
        payload -> 'bad_behaviour' -> 'card' ->> 'name'
    ) as card_name,
    (payload -> 'substitution' -> 'replacement' ->> 'id')::int as replacement_player_id,
    coalesce((payload -> 'player_off' ->> 'permanent')::boolean, false) as player_off_permanent
from {{ source('raw', 'events') }}
