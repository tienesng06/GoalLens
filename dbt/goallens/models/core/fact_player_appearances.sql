-- One row per player named in a lineup, unused substitutes included (minutes_played = 0).
-- seconds_played (exact) and minutes_played (rounded) are actual time on the pitch, added time
-- included, periods 1-4 only; a whole match gives dim_match.duration_seconds / 60, not 90.
with minutes as (
    select
        match_id,
        player_id,
        sum(case when change = 'off' then match_seconds else -match_seconds end) as net_seconds,
        (array_agg(change order by seq desc))[1] as last_change
    from {{ ref('int_pitch_changes') }}
    group by match_id, player_id
),

dismissals as (
    select distinct match_id, player_id
    from {{ ref('stg_events') }}
    where card_name in ('Red Card', 'Second Yellow')
),

played as (
    select
        mi.match_id,
        mi.player_id,
        mi.net_seconds + case when mi.last_change = 'on' then m.duration_seconds else 0 end
            as seconds_played
    from minutes as mi
    inner join {{ ref('dim_match') }} as m using (match_id)
)

select
    l.match_id,
    l.team_id,
    l.player_id,
    l.jersey_number,
    s.player_id is not null as is_starter,
    p.player_id is not null as appeared,
    d.player_id is not null as sent_off,
    coalesce(p.seconds_played, 0) as seconds_played,
    round(coalesce(p.seconds_played, 0) / 60, 2)::numeric(6, 2) as minutes_played
from {{ ref('stg_lineup_players') }} as l
left join {{ ref('stg_starting_xi') }} as s using (match_id, player_id)
left join played as p using (match_id, player_id)
left join dismissals as d using (match_id, player_id)
