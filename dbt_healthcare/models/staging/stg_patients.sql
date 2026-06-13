select
    cast(patient_id as varchar) as patient_id,
    cast(first_name as varchar) as first_name,
    cast(last_name as varchar) as last_name,
    try_cast(dob as date) as dob,
    cast(gender as varchar) as gender,
    cast(email as varchar) as email,
    cast(phone as varchar) as phone,
    cast(address as varchar) as address,
    cast(city as varchar) as city,
    cast(state as varchar) as state,
    cast(zip_code as varchar) as zip_code,
    try_cast(created_date as date) as created_date
from patients
