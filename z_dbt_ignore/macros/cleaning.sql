{% macro to_numeric(col) -%}
    nullif(trim({{ col }}), '')::numeric
{%- endmacro %}

{% macro pct_to_ratio(col) -%}
    nullif(replace(trim({{ col }}), '%', ''), '')::numeric / 100.0
{%- endmacro %}

{% macro extract_int(col) -%}
    nullif(regexp_replace({{ col }}, '\D', '', 'g'), '')::int
{%- endmacro %}

{% macro to_date_es(col) -%}
    to_date(nullif(trim({{ col }}), ''), 'DD/MM/YYYY')
{%- endmacro %}

{% macro yn_to_bool(col) -%}
    case
        when lower(trim({{ col }})) in ('y', 'yes', 's', 'si', 'sí', '1', 'true', 't') then true
        when lower(trim({{ col }})) in ('n', 'no', '0', 'false', 'f') then false
        else null
    end
{%- endmacro %}
