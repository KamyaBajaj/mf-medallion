select d.category,
       count(*) as schemes,
       count_if(not l.is_stale) as active_schemes,
       count(r.isin) as schemes_with_returns,
       round(avg(r.return_1y_pct), 2)      as avg_return_1y_pct,
       round(avg(r.return_3y_cagr_pct), 2) as avg_return_3y_cagr_pct,
       round(avg(r.return_5y_cagr_pct), 2) as avg_return_5y_cagr_pct
from {{ ref('dim_scheme') }} d
left join {{ ref('latest_nav') }} l on l.isin = d.isin
left join {{ ref('scheme_returns') }} r on r.isin = d.isin
group by d.category
