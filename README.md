# Healthcare Data Quality and Governance Monitoring Platform

A no-cost, production-style healthcare data governance portfolio project using Python, Great Expectations, dbt, DuckDB, Airflow, and Streamlit.

DuckDB is used as the local free warehouse so you do not need to pay for Snowflake. The project keeps the same warehouse plus governance design, and the included dbt project can be migrated to Snowflake later by changing the dbt adapter and profile.

## Features

- Synthetic healthcare data for patients, providers, eligibility, and claims.
- 50 plus healthcare data quality business rules.
- 15 to 20 intentional data quality issues plus realistic recurring operational issues.
- Great Expectations validation execution.
- dbt staging models and tests.
- Governance dashboard with a clean classic light Streamlit theme.
- Executive command center with KPIs, domain scorecards, trend analytics, and business impact.
- Failed record drill-down showing record, rule, reason, severity, steward, SLA, risk score, and recommended action.
- Steward workload, issue aging, SLA breach tracking, and filtered issue queue export.
- Rule catalog with 50 plus controls and Great Expectations execution results.
- Data lineage section explaining raw extracts, warehouse, dbt, validation, governance outputs, and dashboard layers.
- 30-day quality score and SLA compliance trend.
- Airflow DAG for a daily validation workflow.

## Folder structure

```text
healthcare_dq_governance/
  app.py
  run_all.py
  requirements.txt
  requirements-airflow.txt
  src/
    generate_synthetic_data.py
    run_quality_checks.py
  data/
    raw/
    warehouse/
    results/
  dbt_healthcare/
    dbt_project.yml
    profiles.yml
    models/
    tests/
  airflow/
    dags/
  .streamlit/
    config.toml
  docs/
    PROJECT_OVERVIEW.md
```

## Step 1: Create and activate a virtual environment

### Windows PowerShell

```powershell
cd healthcare_dq_governance
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks activation, run this once:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

Then activate again.

### macOS or Linux

```bash
cd healthcare_dq_governance
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Step 2: Generate data and run validations

```bash
python run_all.py
```

Expected output:

```text
Synthetic healthcare data created in data/raw and data/warehouse/healthcare.duckdb
Validation complete. Quality score: ... Failed records: ...
```

This creates:

```text
data/raw/patients.csv
data/raw/providers.csv
data/raw/eligibility.csv
data/raw/claims.csv
data/warehouse/healthcare.duckdb
data/results/latest_summary.csv
data/results/failed_records.csv
data/results/rule_catalog.csv
data/results/dq_trend_30_days.csv
data/results/steward_workflow.csv
data/results/great_expectations_results.csv
data/results/issue_aging.csv
data/results/domain_scorecard.csv
data/results/run_history.csv
data/results/business_impact.csv
data/results/data_lineage.csv
```

## Step 3: Run dbt models and tests

```bash
cd dbt_healthcare
dbt debug --profiles-dir .
dbt build --profiles-dir .
cd ..
```

Important: Several dbt tests are expected to fail because the synthetic data intentionally contains bad records. That is the point of the demo. In a real production pipeline, failed tests would block promotion or trigger stewardship workflows.

## Step 4: Run the Streamlit dashboard

```bash
streamlit run app.py
```

Open the local URL shown in your terminal. Usually it is:

```text
http://localhost:8501
```

## Optional: Airflow orchestration

Airflow is optional for the portfolio demo. The DAG file is included here:

```text
airflow/dags/healthcare_dq_governance_dag.py
```

On Windows, use WSL2 or Docker for Airflow. Apache Airflow does not officially support native Windows execution.

To install Airflow in a Linux or WSL2 environment:

```bash
pip install -r requirements-airflow.txt
export HEALTHCARE_DQ_PROJECT_ROOT=$(pwd)
export AIRFLOW_HOME=$(pwd)/airflow_home
airflow db migrate
airflow users create --username admin --firstname Admin --lastname User --role Admin --email admin@example.com --password admin
airflow standalone
```

Copy or symlink the DAG into your Airflow DAGs folder if needed.

## How to explain this in your resume

Healthcare Data Quality and Governance Monitoring Platform

Built a production-style healthcare data governance platform validating patient, provider, eligibility, and claims data across 50 plus business rules using Python, Great Expectations, dbt, DuckDB, Airflow, and Streamlit. Implemented automated quality scoring, failed-record drilldowns, steward assignment, issue aging, SLA breach tracking, domain scorecards, data lineage, business-impact scoring, and 30-day trend analytics on synthetic healthcare datasets with intentional quality defects.

## Troubleshooting

### `streamlit` command not found

Make sure the virtual environment is activated, then run:

```bash
python -m streamlit run app.py
```

### dbt cannot find the profile

Run dbt commands from inside the `dbt_healthcare` folder and include:

```bash
dbt debug --profiles-dir .
```

### Great Expectations import error

Make sure you installed the pinned requirements:

```bash
pip install -r requirements.txt
```

### Airflow install is slow or fails on Windows

Skip Airflow for the live demo and show the included DAG code. Use `python run_all.py` to execute the same workflow locally.
