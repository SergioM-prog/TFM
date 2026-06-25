with source as (
    select * from {{ source('raw_credit_data', 'raw_loans') }}
    {% if var('dev_limit', false) %} limit {{ var('dev_limit') }} {% endif %}
),

cleaned as (
    select
        loan_id,

        -- Puntuaciones e importes (numéricos como texto)
        {{ to_numeric('puntuacion_crediticia_min') }}   as puntuacion_crediticia_min,
        {{ to_numeric('puntuacion_crediticia_max') }}   as puntuacion_crediticia_max,
        {{ to_numeric('puntuacion_crediticia_media') }} as puntuacion_crediticia_media,
        {{ to_numeric('importe_solicitado') }}          as importe_solicitado,
        {{ to_numeric('importe_financiado') }}          as importe_financiado,
        {{ to_numeric('importe_no_financiado') }}       as importe_no_financiado,
        {{ to_numeric('ratio_financiacion') }}          as ratio_financiacion,
        {{ to_numeric('ratio_prestamo_ingresos') }}     as ratio_prestamo_ingresos,
        {{ to_numeric('ingresos_anuales') }}            as ingresos_anuales,
        {{ to_numeric('cuota_mensual') }}               as cuota_mensual,

        -- Porcentajes -> ratio [0,1]
        {{ pct_to_ratio('tipo_interes') }}                     as tipo_interes,
        {{ pct_to_ratio('porcentaje_uso_credito_revolving') }} as porcentaje_uso_credito_revolving,

        -- Unidades de texto -> enteros
        {{ extract_int('plazo_prestamo') }} as plazo_prestamo_meses,
        case
            when antiguedad_laboral ilike '%< 1%' then 0
            else {{ extract_int('antiguedad_laboral') }}
        end as antiguedad_laboral_anios,

        -- Contadores enteros
        {{ to_numeric('impago_ultimos_2_anios') }}::int            as impago_ultimos_2_anios,
        {{ to_numeric('consultas_credito_ultimos_6_meses') }}::int as consultas_credito_ultimos_6_meses,
        {{ to_numeric('lineas_credito_abiertas') }}::int          as lineas_credito_abiertas,
        {{ to_numeric('registros_publicos_negativos') }}::int     as registros_publicos_negativos,
        {{ to_numeric('total_lineas_credito') }}::int             as total_lineas_credito,
        {{ to_numeric('cuentas_hipotecarias') }}::int             as cuentas_hipotecarias,
        {{ to_numeric('bancarrotas_publicas') }}::int             as bancarrotas_publicas,

        -- Saldos y pagos
        {{ to_numeric('saldo_credito_revolving') }} as saldo_credito_revolving,
        {{ to_numeric('capital_pendiente') }}       as capital_pendiente,
        {{ to_numeric('total_pagado') }}            as total_pagado,
        {{ to_numeric('capital_pagado') }}          as capital_pagado,
        {{ to_numeric('intereses_pagados') }}       as intereses_pagados,
        {{ to_numeric('importe_ultimo_pago') }}     as importe_ultimo_pago,

        -- Fechas dd/mm/aaaa
        {{ to_date_es('fecha_emision') }}               as fecha_emision,
        {{ to_date_es('fecha_primera_linea_credito') }} as fecha_primera_linea_credito,
        {{ to_date_es('fecha_ultimo_pago') }}           as fecha_ultimo_pago,
        {{ to_date_es('fecha_proximo_pago') }}          as fecha_proximo_pago,

        -- Booleano
        {{ yn_to_bool('plan_pagos_activo') }} as plan_pagos_activo,

        -- Categóricas (trim + nullif)
        nullif(trim(finalidad_prestamo), '')            as finalidad_prestamo,
        nullif(trim(estado_prestamo), '')               as estado_prestamo,
        nullif(trim(estado_verificacion_ingresos), '')  as estado_verificacion_ingresos,
        nullif(trim(tipo_solicitud), '')                as tipo_solicitud,
        nullif(trim(grado_riesgo), '')                  as grado_riesgo,
        nullif(trim(tipo_vivienda), '')                 as tipo_vivienda

    from source
)

select * from cleaned
