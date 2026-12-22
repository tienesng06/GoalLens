-- minutes_played check (c): each player's changes alternate on, off, on, ... starting with on.
select match_id, player_id, seq, change
from (
    select match_id, player_id, seq, change,
        lag(change) over (partition by match_id, player_id order by seq) as previous
    from {{ ref('int_pitch_changes') }}
) as c
where (previous is null and change <> 'on') or change = previous
