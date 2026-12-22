{#- Use the configured schema name as is (staging, core), never <target>_<name>.
    Environments are separate databases (goallens, goallens_test), not schema prefixes. -#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {{ custom_schema_name if custom_schema_name is not none else target.schema }}
{%- endmacro %}
