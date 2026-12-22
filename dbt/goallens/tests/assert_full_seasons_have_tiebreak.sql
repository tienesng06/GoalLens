-- Leagues break ties differently, so a full season must name its rule: ranking it by goal difference
-- for lack of one would be wrong without anyone noticing.
select c.competition_id, c.season_id, c.competition_name
from {{ ref('dim_competition_season') }} as c
left join {{ ref('expected_season_matches') }} as e using (competition_id, season_id)
where c.coverage_class = 'full' and e.tiebreak is null
