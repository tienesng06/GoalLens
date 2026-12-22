-- The active model scores only the shots it was made for. Penalties and shots without a valid
-- location get the constants measured on its training set (SPEC §10.4).
select p.shot_id, p.method, p.predicted_xg
from {{ source('ml', 'shot_predictions') }} as p
inner join {{ source('ml', 'model_registry') }} as r on r.model_version = p.model_version
inner join {{ ref('fact_shots') }} as s on s.shot_id = p.shot_id
where r.is_active and (
    p.method <> case
        when s.is_penalty then 'penalty_rate'
        when not s.has_valid_location then 'baseline_rate'
        else 'model'
    end
    or (p.method = 'penalty_rate' and p.predicted_xg <> r.penalty_xg)
    or (p.method = 'baseline_rate' and p.predicted_xg <> r.baseline_xg)
)
