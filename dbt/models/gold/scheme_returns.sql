with periods as (
    select * from (values ('1M', 1), ('3M', 3), ('1Y', 12), ('3Y', 36), ('5Y', 60))
        as p(period, months)
),
targets as (
    select l.isin, l.latest_nav as end_nav, p.period, p.months,
           dateadd(month, -p.months, l.latest_nav_date) as target_date
    from {{ ref('latest_nav') }} l
    cross join periods p
    where not l.is_stale
),
starts as (
    select t.isin, t.period, t.months, t.end_nav, h.nav as start_nav
    from targets t
    left join {{ ref('fact_nav') }} h
      on h.isin = t.isin
     and h.nav_date <= t.target_date
     and h.nav_date > dateadd(day, -7, t.target_date)
    qualify row_number() over (partition by t.isin, t.period order by h.nav_date desc) = 1
),
rets as (
    select isin, period,
        case when months <= 12 then round((end_nav / nullif(start_nav, 0) - 1) * 100, 2)
             else round((power(end_nav / nullif(start_nav, 0), 12.0 / months) - 1) * 100, 2)
        end as ret
    from starts
)
select isin,
    max(iff(period = '1M', ret, null)) as return_1m_pct,
    max(iff(period = '3M', ret, null)) as return_3m_pct,
    max(iff(period = '1Y', ret, null)) as return_1y_pct,
    max(iff(period = '3Y', ret, null)) as return_3y_cagr_pct,
    max(iff(period = '5Y', ret, null)) as return_5y_cagr_pct
from rets
group by isin
