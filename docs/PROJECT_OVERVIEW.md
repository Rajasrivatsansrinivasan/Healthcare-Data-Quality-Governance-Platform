# Healthcare Data Quality and Governance Monitoring Platform

This project is a production-style, no-cost local demo for healthcare data quality monitoring.

## What makes it different

Most portfolio data quality projects stop at missing-value counts. This project includes:

- Four healthcare domains: patient demographics, providers, eligibility, and claims.
- 50 plus business rules for completeness, accuracy, format validity, referential integrity, clinical coding, finance, timeliness, and SLA tracking.
- Great Expectations execution for column-level validation.
- dbt models and tests for transformation-layer quality gates.
- Airflow DAG for daily orchestration.
- Streamlit dashboard with quality scores, 30-day trend, issue drill-down, steward assignment, and SLA compliance.
- Synthetic data with intentional issues so the demo is repeatable and safe to publish.

## Free architecture

Snowflake is replaced by DuckDB for the local version. DuckDB is a zero-cost analytical database that lets you demonstrate the same warehouse-style pattern without a paid cloud account.

If you later get a Snowflake trial or employer sandbox, replace the dbt adapter with `dbt-snowflake` and update `profiles.yml`. The rest of the governance logic and dashboard can stay the same.
