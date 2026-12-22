{{ config(post_hook='create index on {{ this }} (match_id)') }}
-- Every event, shootout included. A missing location is normal for many event types and gives
-- has_valid_location = false; out-of-range locations are kept and listed in flagged_events.
select
    event_id,
    match_id,
    event_index,
    period,
    minute,
    second,
    period_seconds,
    type_name,
    team_id,
    player_id,
    possession,
    possession_team_id,
    play_pattern,
    x,
    y,
    coalesce(x between 0 and 120 and y between 0 and 80, false) as has_valid_location,
    under_pressure
from {{ ref('stg_events') }}
