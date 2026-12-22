-- Every event with a player names someone in that team's lineup for the match.
select e.event_id, e.match_id, e.team_id, e.player_id
from {{ ref('fact_events') }} as e
left join {{ ref('fact_player_appearances') }} as a using (match_id, team_id, player_id)
where e.player_id is not null and a.player_id is null
