with isins as (
    select isin_primary as isin, * from {{ ref('stg_amfi_scheme') }}
    union all
    select isin_secondary as isin, * from {{ ref('stg_amfi_scheme') }}
)
select isin, scheme_code, scheme_nav_name as scheme_name, amc_name,
       scheme_type, scheme_category as category, launch_date
from isins
where isin is not null
qualify row_number() over (partition by isin order by scheme_code) = 1
