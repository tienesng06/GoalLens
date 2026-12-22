{{ config(materialized='view') }}
-- Length and start of periods 1-4 in seconds since kick-off. A period ends at the latest
-- "Half End" of the two teams; the shootout (period 5) is not playing time.
with period_ends as (
    select match_id, period, max(period_seconds) as duration_seconds
    from {{ ref('stg_events') }}
    where type_name = 'Half End' and period between 1 and 4
    group by match_id, period
)

select
    match_id,
    period,
    duration_seconds,
    coalesce(sum(duration_seconds) over (
        partition by match_id order by period
        rows between unbounded preceding and 1 preceding
    ), 0) as start_seconds
from period_ends
