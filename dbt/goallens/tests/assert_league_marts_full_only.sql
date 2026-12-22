-- SPEC §3.5: league analysis needs a full season.
select l.mart, l.competition_id, l.season_id, c.coverage_class
from (
    select 'mart_league_table' as mart, competition_id, season_id
    from {{ ref('mart_league_table') }}
    union
    select 'mart_league_season', competition_id, season_id
    from {{ ref('mart_league_season') }}
) as l
left join {{ ref('dim_competition_season') }} as c using (competition_id, season_id)
where c.coverage_class is distinct from 'full'
