-- Events kept in core but excluded by a content rule, one row per event × reason, so every
-- exclusion is countable and explainable (SPEC §8.2). Nothing is deleted.
select event_id, match_id, event_index, type_name, 'location_out_of_range' as reason_code, x, y
from {{ ref('stg_events') }}
where x is not null and not (x between 0 and 120 and y between 0 and 80)
union all
select event_id, match_id, event_index, type_name, 'penalty_shootout', x, y
from {{ ref('stg_events') }}
where type_name = 'Shot' and period = 5
