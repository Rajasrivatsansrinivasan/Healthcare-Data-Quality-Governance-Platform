select *
from {{ ref('stg_eligibility') }}
where coverage_end < coverage_start
