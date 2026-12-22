{#- Fails for every row whose value lies outside [min_value, max_value]. NULL values are skipped:
    pair with not_null where a value is required. Bounds may be SQL expressions that refer to
    the tested row as t. -#}
{% test in_range(model, column_name, min_value, max_value) %}
select *
from (select * from {{ model }}) as t
where {{ column_name }} < {{ min_value }} or {{ column_name }} > {{ max_value }}
{% endtest %}
