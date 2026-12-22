-- minutes_played check (b): a team with no dismissal and no Player Off in a match has 11
-- players on the pitch throughout, so its on-pitch seconds add up to exactly 11 × the match's
-- duration. Summed from the unrounded change times: each "on" adds the time left in the match,
-- each "off" takes it back, so one player off by a single second fails the test.
with excluded as (
    select distinct match_id, team_id
    from {{ ref('int_pitch_changes') }}
    where reason in ('Red Card', 'Second Yellow', 'Player Off')
)

select c.match_id, c.team_id,
    sum(case when c.change = 'on' then 1 else -1 end * (m.duration_seconds - c.match_seconds))
        as seconds,
    11 * max(m.duration_seconds) as expected
from {{ ref('int_pitch_changes') }} as c
inner join {{ ref('dim_match') }} as m using (match_id)
left join excluded as x using (match_id, team_id)
where x.match_id is null
group by c.match_id, c.team_id
having sum(case when c.change = 'on' then 1 else -1 end * (m.duration_seconds - c.match_seconds))
    <> 11 * max(m.duration_seconds)
