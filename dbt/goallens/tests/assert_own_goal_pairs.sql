{{ config(severity='warn') }}
-- Each "Own Goal For" should have an "Own Goal Against" in the same match.
select match_id,
    count(*) filter (where type_name = 'Own Goal For') as own_goal_for,
    count(*) filter (where type_name = 'Own Goal Against') as own_goal_against
from {{ ref('fact_events') }}
where type_name in ('Own Goal For', 'Own Goal Against')
group by match_id
having count(*) filter (where type_name = 'Own Goal For')
    <> count(*) filter (where type_name = 'Own Goal Against')
