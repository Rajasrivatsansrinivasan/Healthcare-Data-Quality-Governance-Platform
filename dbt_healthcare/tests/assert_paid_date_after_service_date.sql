select *
from {{ ref('stg_claims') }}
where paid_date is not null and paid_date < service_date
