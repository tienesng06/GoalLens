-- minutes_played check (b): a team with no dismissal and no Player Off in a match has 11
-- players on the pitch throughout, so its players' seconds add up to exactly 11 × the match's
-- duration. Reads the fact table the marts use, unrounded: one player off by a second fails.
with excluded as (
    select distinct match_id, team_id
    from {{ ref('int_pitch_changes') }}
    where reason in ('Red Card', 'Second Yellow', 'Player Off')
)

select a.match_id, a.team_id, sum(a.seconds_played) as seconds,
    11 * max(m.duration_seconds) as expected
from {{ ref('fact_player_appearances') }} as a
inner join {{ ref('dim_match') }} as m using (match_id)
left join excluded as x using (match_id, team_id)
where x.match_id is null
group by a.match_id, a.team_id
having sum(a.seconds_played) <> 11 * max(m.duration_seconds)
