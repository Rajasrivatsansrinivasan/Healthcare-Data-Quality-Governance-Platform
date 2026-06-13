select *
from {{ ref('stg_claims') }}
where allowed_amount > billed_amount
