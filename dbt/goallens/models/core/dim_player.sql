-- One row per player. Name, nickname and country can differ between matches; each takes its
-- most frequent value, then the value from the latest match, then the alphabetically first.
-- No team column: 11 players in PL 2015/16 played for two teams (see fact_player_appearances).
with appearances as (
    select l.player_id, l.player_name, l.player_nickname, l.country_name, m.match_date
    from {{ ref('stg_lineup_players') }} as l
    inner join {{ ref('stg_matches') }} as m using (match_id)
)

{% for column in ['player_name', 'player_nickname', 'country_name'] %}
, {{ column }}_choice as (
    select distinct on (player_id) player_id, {{ column }}
    from appearances
    group by player_id, {{ column }}
    order by player_id, count(*) desc, max(match_date) desc, {{ column }}
)
{% endfor %}

select player_id, n.player_name, k.player_nickname, c.country_name
from player_name_choice as n
inner join player_nickname_choice as k using (player_id)
inner join country_name_choice as c using (player_id)
