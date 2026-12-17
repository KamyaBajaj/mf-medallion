{{ config(materialized='incremental', unique_key=['scheme_code', 'nav_date']) }}

with source as (
    select * from
    {% if is_incremental() %}
        {{ source('bronze', 'NAVALL_RAW_STREAM') }}
    {% else %}
        {{ source('bronze', 'NAVALL_RAW') }}
    {% endif %}
),

typed as (
    select
        try_to_number(SCHEME_CODE)              as scheme_code,
        try_to_date(NAV_DATE, 'DD-Mon-YYYY')    as nav_date,
        try_to_number(NAV, 18, 6)               as nav,
        trim(SCHEME_NAME)                       as scheme_name,
        trim(AMC_NAME)                          as amc_name,
        FILE_DATE                               as file_date,
        LOADED_AT                               as loaded_at
    from source
)

select * from typed
where scheme_code is not null
  and nav > 0
  and nav_date <= current_date()
qualify row_number() over (
    partition by scheme_code, nav_date
    order by file_date desc, loaded_at desc) = 1