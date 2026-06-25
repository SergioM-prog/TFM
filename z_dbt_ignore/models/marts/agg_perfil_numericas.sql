{{ config(materialized='table') }}

{% set numeric_cols = [
    'puntuacion_crediticia_min', 'puntuacion_crediticia_max', 'puntuacion_crediticia_media',
    'importe_solicitado', 'importe_financiado', 'importe_no_financiado', 'ratio_financiacion',
    'ratio_prestamo_ingresos', 'ingresos_anuales', 'cuota_mensual', 'tipo_interes',
    'porcentaje_uso_credito_revolving', 'plazo_prestamo_meses', 'antiguedad_laboral_anios',
    'impago_ultimos_2_anios', 'consultas_credito_ultimos_6_meses', 'lineas_credito_abiertas',
    'registros_publicos_negativos', 'total_lineas_credito', 'cuentas_hipotecarias',
    'bancarrotas_publicas', 'saldo_credito_revolving', 'capital_pendiente', 'total_pagado',
    'capital_pagado', 'intereses_pagados', 'importe_ultimo_pago'
] %}

{% for c in numeric_cols %}
select
    '{{ c }}'::text as variable,
    count({{ c }})                                                  as n,
    count(*) - count({{ c }})                                       as n_nulos,
    round((count(*) - count({{ c }}))::numeric / nullif(count(*), 0), 4) as pct_nulos,
    min({{ c }})                                                    as minimo,
    percentile_cont(0.25) within group (order by {{ c }})           as p25,
    percentile_cont(0.50) within group (order by {{ c }})           as mediana,
    percentile_cont(0.75) within group (order by {{ c }})           as p75,
    max({{ c }})                                                    as maximo,
    avg({{ c }})                                                    as media,
    stddev_samp({{ c }})                                            as desv_std
from {{ ref('fct_loans') }}
{% if not loop.last %}union all{% endif %}
{% endfor %}
