-- SPEC §3.5: club analysis needs a full season, or the club that is in every match of a
-- single_club season.
select k.mart, k.competition_id, k.season_id, k.team_id, c.coverage_class
from (
    select 'mart_club_season' as mart, competition_id, season_id, team_id
    from {{ ref('mart_club_season') }}
    union
    select 'mart_club_match_trend', competition_id, season_id, team_id
    from {{ ref('mart_club_match_trend') }}
) as k
left join {{ ref('dim_competition_season') }} as c using (competition_id, season_id)
where c.coverage_class is null
    or c.coverage_class not in ('full', 'single_club')
    or (c.coverage_class = 'single_club' and exists (
        select 1
        from {{ ref('dim_match') }} as m
        where m.competition_id = k.competition_id
            and m.season_id = k.season_id
            and k.team_id not in (m.home_team_id, m.away_team_id)
    ))
