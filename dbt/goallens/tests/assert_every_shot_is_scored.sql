-- With an active model every in-game shot needs its prediction: a missing one must stop the build,
-- not fall back to StatsBomb's xG. It reads no mart, so dbt runs it before mart_match_shots and a
-- failure keeps the old marts.
select s.shot_id, r.model_version
from {{ ref('fact_shots') }} as s
inner join {{ source('ml', 'model_registry') }} as r on r.is_active
left join {{ source('ml', 'shot_predictions') }} as p
    on p.shot_id = s.shot_id and p.model_version = r.model_version
where p.shot_id is null
