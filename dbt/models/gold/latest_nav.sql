with latest as (
    select isin, max(nav_date) as latest_nav_date, max_by(nav, nav_date) as latest_nav
    from {{ ref('fact_nav') }}
    group by isin
),
ref_date as (select max(latest_nav_date) as d from latest)
select l.isin, s.scheme_code, s.scheme_name, s.amc_name, s.category,
       l.latest_nav_date, l.latest_nav,
       datediff(day, l.latest_nav_date, r.d)     as days_behind,
       datediff(day, l.latest_nav_date, r.d) > 7 as is_stale
from latest l
cross join ref_date r
left join {{ ref('dim_scheme') }} s on s.isin = l.isin
