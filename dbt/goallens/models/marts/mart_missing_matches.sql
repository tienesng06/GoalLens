-- Matches of a full season that the source lacks, with team names, so the dashboard can say why a table
-- differs from the official one. No other mart reads this: outside scores never enter a number.
select
    s.competition_id,
    s.season_id,
    h.team_name as home_team_name,
    a.team_name as away_team_name,
    s.home_score,
    s.away_score
from {{ ref('missing_matches') }} as s
inner join {{ ref('dim_competition_season') }} as c using (competition_id, season_id)
left join {{ ref('dim_team') }} as h on h.team_id = s.home_team_id
left join {{ ref('dim_team') }} as a on a.team_id = s.away_team_id
where c.coverage_class = 'full'
