with combined as (
    select isin, nav_date, nav, 2 as priority
    from {{ source('silver_legacy', 'NAV_HISTORY') }}
    union all
    select s.isin, n.nav_date, n.nav, 1
    from {{ ref('stg_nav_daily') }} n
    join {{ ref('dim_scheme') }} s on s.scheme_code = n.scheme_code
)
select isin, nav_date, nav
from combined
qualify row_number() over (partition by isin, nav_date order by priority) = 1
