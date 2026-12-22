-- Pass-specific columns. Absent flags mean false (SPEC §4.2). pass.goal_assist and pass.shot_assist
-- are left out on purpose: they say how the following shot ended (SPEC §4.4).
select
    event_id as pass_id,
    match_id,
    payload -> 'pass' -> 'type' ->> 'name' as pass_type,
    coalesce((payload -> 'pass' ->> 'cross')::boolean, false) as is_cross,
    coalesce((payload -> 'pass' ->> 'cut_back')::boolean, false) as is_cut_back,
    coalesce((payload -> 'pass' ->> 'through_ball')::boolean, false)
    or coalesce(payload -> 'pass' -> 'technique' ->> 'name' = 'Through Ball', false)
        as is_through_ball
from {{ source('raw', 'events') }}
where payload -> 'type' ->> 'name' = 'Pass'
