-- One row per player named in a lineup, unused substitutes included (minutes_played = 0).
-- minutes_played is actual time on the pitch including added time, periods 1-4 only; a player
-- who plays the whole match gets dim_match.duration_seconds / 60, not 90.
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
)

select
    l.match_id,
    l.team_id,
    l.player_id,
    l.jersey_number,
    s.player_id is not null as is_starter,
    mi.player_id is not null as appeared,
    d.player_id is not null as sent_off,
    coalesce(round(
        (mi.net_seconds + case when mi.last_change = 'on' then m.duration_seconds else 0 end) / 60,
        2
    ), 0)::numeric(6, 2) as minutes_played
from {{ ref('stg_lineup_players') }} as l
inner join {{ ref('dim_match') }} as m using (match_id)
left join {{ ref('stg_starting_xi') }} as s using (match_id, player_id)
left join minutes as mi using (match_id, player_id)
left join dismissals as d using (match_id, player_id)
