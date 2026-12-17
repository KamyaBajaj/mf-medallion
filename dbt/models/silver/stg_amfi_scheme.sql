{{ config(materialized='table') }}

select
    try_to_number(CODE)                           as scheme_code,
    AMC                                           as amc_name,
    SCHEME_NAME                                   as scheme_name,
    SCHEME_NAV_NAME                               as scheme_nav_name,
    SCHEME_TYPE                                   as scheme_type,
    SCHEME_CATEGORY                               as scheme_category,
    SCHEME_MIN_AMOUNT                             as min_amount_text,
    try_to_date(LAUNCH_DATE, 'DD-MON-YYYY')       as launch_date,
    try_to_date(CLOSURE_DATE, 'DD-MON-YYYY')      as closure_date,
    regexp_substr(ISIN_RAW, 'IN[A-Z0-9]{10}', 1, 1) as isin_primary,
    regexp_substr(ISIN_RAW, 'IN[A-Z0-9]{10}', 1, 2) as isin_secondary,
    FILE_NAME                                     as file_name,
    LOADED_AT                                     as loaded_at
from {{ source('bronze', 'AMFI_SCHEME_RAW') }}
qualify row_number() over (partition by CODE order by LOADED_AT desc) = 1
