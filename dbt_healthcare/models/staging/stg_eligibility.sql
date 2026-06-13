select
    cast(eligibility_id as varchar) as eligibility_id,
    cast(patient_id as varchar) as patient_id,
    cast(payer_id as varchar) as payer_id,
    cast(plan_id as varchar) as plan_id,
    try_cast(coverage_start as date) as coverage_start,
    try_cast(coverage_end as date) as coverage_end,
    cast(member_status as varchar) as member_status
from eligibility
