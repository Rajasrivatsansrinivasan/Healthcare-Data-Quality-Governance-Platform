select
    cast(claim_id as varchar) as claim_id,
    cast(patient_id as varchar) as patient_id,
    cast(provider_id as varchar) as provider_id,
    try_cast(service_date as date) as service_date,
    try_cast(paid_date as date) as paid_date,
    cast(diagnosis_code as varchar) as diagnosis_code,
    cast(procedure_code as varchar) as procedure_code,
    try_cast(billed_amount as double) as billed_amount,
    try_cast(allowed_amount as double) as allowed_amount,
    try_cast(paid_amount as double) as paid_amount,
    cast(claim_status as varchar) as claim_status,
    cast(source_system as varchar) as source_system
from claims
