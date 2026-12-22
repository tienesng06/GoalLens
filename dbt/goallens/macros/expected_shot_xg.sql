{# For tests only: fact_shots with the xG in use, looked up without mart_match_shots so that a test
   does not compare a mart with itself. #}
{% macro expected_shot_xg() -%}
(
    select s.*,
        case
            when exists (select from {{ source('ml', 'model_registry') }} where is_active) then (
                select p.predicted_xg
                from {{ source('ml', 'shot_predictions') }} as p
                inner join {{ source('ml', 'model_registry') }} as r using (model_version)
                where r.is_active and p.shot_id = s.shot_id
            )
            else s.statsbomb_xg
        end as xg
    from {{ ref('fact_shots') }} as s
)
{%- endmacro %}
