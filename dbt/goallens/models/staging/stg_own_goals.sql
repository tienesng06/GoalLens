-- "Own Goal For" events: team_id is the team credited with the goal. Each has an
-- "Own Goal Against" twin for the conceding team.
select
    event_id,
    match_id,
    event_index,
    (payload ->> 'period')::int as period,
    (payload ->> 'minute')::int as minute,
    (payload ->> 'second')::int as second,
    (payload -> 'team' ->> 'id')::int as benefiting_team_id
from {{ source('raw', 'events') }}
where payload -> 'type' ->> 'name' = 'Own Goal For'
