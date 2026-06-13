select
    cast(provider_id as varchar) as provider_id,
    cast(npi as varchar) as npi,
    cast(provider_name as varchar) as provider_name,
    cast(specialty as varchar) as specialty,
    cast(state as varchar) as state,
    cast(active_flag as varchar) as active_flag
from providers
