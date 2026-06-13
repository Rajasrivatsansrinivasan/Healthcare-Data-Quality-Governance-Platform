select c.*
from {{ ref('stg_claims') }} c
left join {{ ref('stg_eligibility') }} e
  on c.patient_id = e.patient_id
where e.patient_id is null
