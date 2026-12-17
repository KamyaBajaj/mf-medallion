select scheme_code, nav_date
from {{ ref('stg_nav_daily') }}
group by 1, 2
having count(*) > 1