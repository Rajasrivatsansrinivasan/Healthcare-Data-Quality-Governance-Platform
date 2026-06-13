select
    domain,
    severity,
    count(*) as issue_count
from read_csv_auto('../data/results/failed_records.csv')
group by domain, severity
