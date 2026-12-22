select
    event_id,
    match_id,
    benefiting_team_id,
    event_index,
    period,
    minute,
    second
from {{ ref('stg_own_goals') }}
