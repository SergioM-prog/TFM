{{ config(materialized='table') }}

{% set cat_cols = [
    'finalidad_prestamo', 'grado_riesgo', 'tipo_vivienda', 'estado_prestamo',
    'estado_verificacion_ingresos', 'tipo_solicitud'
] %}

{% for c in cat_cols %}
select
    '{{ c }}'::text                                     as variable,
    coalesce({{ c }}::text, '(sin valor)')              as categoria,
    count(*)                                            as n_prestamos,
    round(count(*)::numeric / sum(count(*)) over (), 4) as pct,
    round(avg(case when es_impago then 1.0 else 0.0 end), 4) as tasa_impago
from {{ ref('fct_loans') }}
group by 1, 2
{% if not loop.last %}union all{% endif %}
{% endfor %}
