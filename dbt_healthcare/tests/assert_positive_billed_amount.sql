select *
from {{ ref('stg_claims') }}
where billed_amount <= 0
