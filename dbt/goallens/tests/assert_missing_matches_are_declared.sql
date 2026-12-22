-- 1) A full season with fewer matches than expected names every missing one, no more and no less.
--    Seasons that are not full are not asked: nobody lists the 272 other Bundesliga matches.
-- 2) A declared match that the source has after all must leave the seed.
select c.competition_id, c.season_id, c.expected_matches - c.matches_loaded as missing,
    count(s.home_team_id) as declared
from {{ ref('dim_competition_season') }} as c
left join {{ ref('missing_matches') }} as s using (competition_id, season_id)
where c.coverage_class = 'full'
group by c.competition_id, c.season_id, c.expected_matches, c.matches_loaded
having count(s.home_team_id) <> c.expected_matches - c.matches_loaded
union all
select s.competition_id, s.season_id, null, null
from {{ ref('missing_matches') }} as s
inner join {{ ref('dim_match') }} as m
    using (competition_id, season_id, home_team_id, away_team_id)
