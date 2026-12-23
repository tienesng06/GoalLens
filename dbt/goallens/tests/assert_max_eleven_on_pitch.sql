-- minutes_played check (a): a team never has more than 11 players on the pitch. Changes at the
-- same time count "off" before "on": in a substitution the two players change at the same moment.
with running as (
    select match_id, team_id, match_seconds,
        sum(case when change = 'on' then 1 else -1 end) over (
            partition by match_id, team_id
            order by match_seconds, change = 'on', player_id
        ) as on_pitch
    from {{ ref('int_pitch_changes') }}
)

select match_id, team_id, max(on_pitch) as most_on_pitch
from running
group by match_id, team_id
having max(on_pitch) > 11
