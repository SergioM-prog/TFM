{{ config(materialized='table') }}

{% set numeric_cols = [
    'importe_solicitado', 'importe_financiado', 'ingresos_anuales', 'cuota_mensual',
    'tipo_interes', 'porcentaje_uso_credito_revolving', 'plazo_prestamo_meses',
    'antiguedad_laboral_anios', 'ratio_prestamo_ingresos', 'saldo_credito_revolving',
    'capital_pendiente', 'total_pagado', 'lineas_credito_abiertas', 'total_lineas_credito',
    'puntuacion_crediticia_media'
] %}

{% for c in numeric_cols %}
select
    '{{ c }}'::text as variable,
    width_bucket(f.{{ c }}, b.mn, b.mx_adj, 20) as bucket,
    round((b.mn + (b.mx_adj - b.mn) * (width_bucket(f.{{ c }}, b.mn, b.mx_adj, 20) - 1) / 20.0)::numeric, 2) as rango_min,
    round((b.mn + (b.mx_adj - b.mn) * width_bucket(f.{{ c }}, b.mn, b.mx_adj, 20) / 20.0)::numeric, 2)       as rango_max,
    count(*) as n_prestamos,
    round(count(*)::numeric / sum(count(*)) over (), 4) as pct
from {{ ref('fct_loans') }} f
cross join (
    select
        min({{ c }}) as mn,
        greatest(max({{ c }}), min({{ c }}) + 1) as mx_adj
    from {{ ref('fct_loans') }}
    where {{ c }} is not null
) b
where f.{{ c }} is not null
group by 1, 2, b.mn, b.mx_adj
{% if not loop.last %}union all{% endif %}
{% endfor %}
