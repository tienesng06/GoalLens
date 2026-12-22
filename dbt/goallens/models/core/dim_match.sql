select
    m.match_id,
    m.competition_id,
    m.season_id,
    m.match_date,
    m.kick_off,
    m.match_week,
    m.competition_stage,
    m.home_team_id,
    m.away_team_id,
    m.home_score,
    m.away_score,
    p.duration_seconds,
    m.data_version,
    m.last_updated
from {{ ref('stg_matches') }} as m
left join (
    select match_id, sum(duration_seconds) as duration_seconds
    from {{ ref('int_match_periods') }}
    group by match_id
) as p using (match_id)
