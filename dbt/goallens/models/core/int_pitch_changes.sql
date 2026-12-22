{{ config(materialized='view') }}
-- Every time a player came on or went off, in seconds since kick-off (periods 1-4).
-- Event times past the period's end (events after "Half End") are clamped to the end.
with timed as (
    select
        e.match_id,
        e.event_index,
        e.team_id,
        e.player_id,
        e.type_name,
        e.card_name,
        e.replacement_player_id,
        p.start_seconds + least(e.period_seconds, p.duration_seconds) as match_seconds
    from {{ ref('stg_events') }} as e
    inner join {{ ref('int_match_periods') }} as p using (match_id, period)
    where e.type_name in ('Substitution', 'Player Off', 'Player On')
        or e.card_name in ('Red Card', 'Second Yellow')
),

moves as (
    select match_id, event_index, team_id, player_id, 0::numeric as match_seconds,
        'on' as change, 'Starting XI' as reason
    from {{ ref('stg_starting_xi') }}
    union all
    select match_id, event_index, team_id, player_id, match_seconds, 'off', 'Substitution'
    from timed where type_name = 'Substitution'
    union all
    select match_id, event_index, team_id, replacement_player_id, match_seconds, 'on',
        'Substitution'
    from timed where type_name = 'Substitution'
    union all
    select match_id, event_index, team_id, player_id, match_seconds, 'off', 'Player Off'
    from timed where type_name = 'Player Off'
    union all
    select match_id, event_index, team_id, player_id, match_seconds, 'on', 'Player On'
    from timed where type_name = 'Player On'
),

-- A card ends a player's time only if the player was on the pitch: their latest move at or
-- before the card (an "on" wins a tie) is "on". A dismissal is final: only the first card counts.
sent_off as (
    select distinct on (c.match_id, c.player_id)
        c.match_id, c.event_index, c.team_id, c.player_id, c.match_seconds,
        'off' as change, c.card_name as reason
    from timed as c
    where c.card_name in ('Red Card', 'Second Yellow')
        and (
            select m.change from moves as m
            where m.match_id = c.match_id and m.player_id = c.player_id
                and m.match_seconds <= c.match_seconds
            order by m.match_seconds desc, m.change = 'on' desc
            limit 1
        ) = 'on'
    order by c.match_id, c.player_id, c.match_seconds
),

changes as (
    select * from moves
    union all
    select * from sent_off
)

select
    match_id,
    team_id,
    player_id,
    -- At equal times "off" sorts before "on", so a substitution never shows 12 on the pitch.
    row_number() over (
        partition by match_id, player_id
        order by match_seconds, change = 'on', event_index
    ) as seq,
    match_seconds,
    change,
    reason,
    event_index
from changes
