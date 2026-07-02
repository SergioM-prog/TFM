{{ config(materialized='table') }}

select *
from {{ ref('int_credit__loans_enriched') }}
