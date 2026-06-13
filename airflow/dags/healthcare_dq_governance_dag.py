from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime

from airflow import DAG
from airflow.operators.python import PythonOperator

PROJECT_ROOT = os.environ.get("HEALTHCARE_DQ_PROJECT_ROOT", "/opt/airflow/healthcare_dq_governance")


def run_python_script(script_relative_path: str) -> None:
    script_path = os.path.join(PROJECT_ROOT, script_relative_path)
    subprocess.run([sys.executable, script_path], check=True, cwd=PROJECT_ROOT)


with DAG(
    dag_id="healthcare_data_quality_governance_daily",
    description="Daily healthcare data quality validation with Great Expectations, dbt, and stewardship outputs.",
    start_date=datetime(2026, 1, 1),
    schedule_interval="0 6 * * *",
    catchup=False,
    tags=["healthcare", "data-quality", "governance"],
) as dag:
    generate_synthetic_data = PythonOperator(
        task_id="generate_synthetic_healthcare_data",
        python_callable=run_python_script,
        op_args=["src/generate_synthetic_data.py"],
    )

    run_dbt_models_and_tests = PythonOperator(
        task_id="run_dbt_models_and_tests",
        python_callable=lambda: subprocess.run(
            ["dbt", "build", "--profiles-dir", "."],
            cwd=os.path.join(PROJECT_ROOT, "dbt_healthcare"),
            check=False,
        ),
    )

    run_quality_validation = PythonOperator(
        task_id="run_great_expectations_and_governance_rules",
        python_callable=run_python_script,
        op_args=["src/run_quality_checks.py"],
    )

    generate_synthetic_data >> run_dbt_models_and_tests >> run_quality_validation
