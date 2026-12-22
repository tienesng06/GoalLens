-- minutes_played check (d): a player has minutes if and only if the lineup lists at least one
-- position spell. The two sources are independent, so a mismatch points to a bug in the events
-- logic or to a source error.
select a.match_id, a.player_id, a.minutes_played, l.has_positions
from {{ ref('fact_player_appearances') }} as a
inner join {{ ref('stg_lineup_players') }} as l using (match_id, player_id)
where (a.minutes_played > 0) <> l.has_positions
