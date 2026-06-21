with stg as (
    select * from {{ ref('stg_credit__loans') }}
)

select
    *,

    -- Variable objetivo del futuro modelo de impago.
    case
        when lower(estado_prestamo) in (
            'cobro dudoso/default', 'default', 'cancelado', 'amortizado anticipadamente',
            'en mora', 'impago',
            'atrasado 16-30 días', 'atrasado 31-120 días'
        ) then true
        when lower(estado_prestamo) in (
            'pagado completamente', 'al corriente', 'periodo de gracia'
        ) then false
        else null
    end as es_impago,

    extract(year  from fecha_emision)::int as anio_emision,
    extract(month from fecha_emision)::int as mes_emision

from stg
