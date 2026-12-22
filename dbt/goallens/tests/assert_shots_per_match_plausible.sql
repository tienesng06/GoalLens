{{ config(severity='warn') }}
-- Volume check: an in-game shot count outside 5-60 suggests a truncated or duplicated match
-- (PL 2015/16 ranges from 7 to 45).
select m.match_id, count(s.shot_id) as shots
from {{ ref('dim_match') }} as m
left join {{ ref('fact_shots') }} as s using (match_id)
group by m.match_id
having count(s.shot_id) not between 5 and 60
