select
    competition_id,
    season_id,
    payload ->> 'competition_name' as competition_name,
    payload ->> 'season_name' as season_name,
    payload ->> 'country_name' as country_name,
    payload ->> 'competition_gender' as competition_gender,
    coalesce((payload ->> 'competition_youth')::boolean, false) as competition_youth,
    coalesce((payload ->> 'competition_international')::boolean, false)
        as competition_international
from {{ source('raw', 'competitions') }}
