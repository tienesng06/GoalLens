-- Every player in an event, or coming on as a substitute, is in that team's lineup for the
-- match. fact_player_appearances is built from lineups, so a player missing there would lose
-- their minutes silently.
select e.match_id, e.team_id, e.player_id, 'event' as found_in
from {{ ref('fact_events') }} as e
left join {{ ref('fact_player_appearances') }} as a using (match_id, team_id, player_id)
where e.player_id is not null and a.player_id is null
union all
select c.match_id, c.team_id, c.player_id, 'pitch change'
from {{ ref('int_pitch_changes') }} as c
left join {{ ref('fact_player_appearances') }} as a using (match_id, team_id, player_id)
where a.player_id is null
