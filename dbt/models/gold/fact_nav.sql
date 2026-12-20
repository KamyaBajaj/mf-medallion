{{ config(materialized='incremental', unique_key=['isin', 'nav_date']) }}

with history as (
    select scheme_code, nav_date, nav, loaded_at, 'HISTORY' as source
    from {{ source('bronze', 'NAV_HISTORY_MFAPI') }}
    {% if is_incremental() %}
    where loaded_at > (select coalesce(max(loaded_at), '1900-01-01')
                       from {{ this }} where source = 'HISTORY')
    {% endif %}
),

daily as (
    select scheme_code, nav_date, nav, loaded_at, 'DAILY' as source
    from {{ ref('stg_nav_daily') }}
    {% if is_incremental() %}
    where loaded_at > (select coalesce(max(loaded_at), '1900-01-01')
                       from {{ this }} where source = 'DAILY')
    {% endif %}
),

combined as (
    select * from history
    union all
    select * from daily
)

select s.isin, c.nav_date, c.nav, c.source, c.loaded_at
from combined c
join {{ ref('dim_scheme') }} s on s.scheme_code = c.scheme_code
qualify row_number() over (
    partition by s.isin, c.nav_date
    order by iff(c.source = 'DAILY', 1, 2), c.loaded_at desc) = 1