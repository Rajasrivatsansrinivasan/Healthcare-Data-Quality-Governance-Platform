from __future__ import annotations

import os
from datetime import date, timedelta
import random

import duckdb
import numpy as np
import pandas as pd
from faker import Faker

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RAW_DIR = os.path.join(ROOT, "data", "raw")
WAREHOUSE_DIR = os.path.join(ROOT, "data", "warehouse")
DB_PATH = os.path.join(WAREHOUSE_DIR, "healthcare.duckdb")

fake = Faker()
random.seed(42)
np.random.seed(42)

VALID_ICD10 = ["E119", "I10", "J45909", "M545", "N390", "R079", "K219", "F419", "E785", "Z0000"]
VALID_CPT = ["99213", "99214", "83036", "80053", "93000", "71046", "36415", "81002", "90471", "90686"]
SPECIALTIES = ["Internal Medicine", "Cardiology", "Orthopedics", "Pediatrics", "Radiology"]


def valid_npi() -> str:
    """Generate a 10 digit NPI-like identifier."""
    return str(random.randint(1000000000, 1999999999))


def make_dirs() -> None:
    os.makedirs(RAW_DIR, exist_ok=True)
    os.makedirs(WAREHOUSE_DIR, exist_ok=True)


def generate_patients(n: int = 120) -> pd.DataFrame:
    rows = []
    for i in range(1, n + 1):
        gender = random.choice(["M", "F"])
        dob = fake.date_between(start_date="-82y", end_date="-1y")
        rows.append(
            {
                "patient_id": f"P{i:05d}",
                "first_name": fake.first_name_male() if gender == "M" else fake.first_name_female(),
                "last_name": fake.last_name(),
                "dob": dob.isoformat(),
                "gender": gender,
                "email": fake.email(),
                "phone": fake.msisdn()[:10],
                "address": fake.street_address(),
                "city": fake.city(),
                "state": fake.state_abbr(),
                "zip_code": fake.postcode()[:5],
                "created_date": fake.date_between(start_date="-2y", end_date="today").isoformat(),
            }
        )
    df = pd.DataFrame(rows)

    # Intentional issues
    df.loc[2, "patient_id"] = df.loc[1, "patient_id"]  # duplicate patient id
    df.loc[5, "dob"] = "2030-01-01"  # future DOB
    df.loc[8, "gender"] = "X"  # invalid gender
    df.loc[10, "email"] = "not-an-email"  # invalid email
    df.loc[12, "zip_code"] = "ABCDE"  # invalid zip
    df.loc[15, "phone"] = "12345"  # invalid phone
    df.loc[20, "last_name"] = ""  # missing last name
    return df


def generate_providers(n: int = 35) -> pd.DataFrame:
    rows = []
    for i in range(1, n + 1):
        rows.append(
            {
                "provider_id": f"PR{i:04d}",
                "npi": valid_npi(),
                "provider_name": fake.company(),
                "specialty": random.choice(SPECIALTIES),
                "state": fake.state_abbr(),
                "active_flag": random.choice(["Y", "Y", "Y", "N"]),
            }
        )
    df = pd.DataFrame(rows)

    # Intentional issues
    df.loc[3, "npi"] = "12345"  # invalid NPI length
    df.loc[6, "npi"] = df.loc[5, "npi"]  # duplicate NPI
    df.loc[9, "specialty"] = "Astrology"  # invalid specialty
    df.loc[12, "active_flag"] = "Maybe"  # invalid active flag
    df.loc[14, "provider_name"] = ""  # missing name
    return df


def generate_eligibility(patients: pd.DataFrame, n: int = 150) -> pd.DataFrame:
    unique_patient_ids = patients["patient_id"].drop_duplicates().tolist()
    rows = []
    for i in range(1, n + 1):
        start = fake.date_between(start_date="-18mo", end_date="today")
        end = start + timedelta(days=random.randint(60, 420))
        rows.append(
            {
                "eligibility_id": f"E{i:05d}",
                "patient_id": random.choice(unique_patient_ids),
                "payer_id": random.choice(["AETNA", "BCBS", "CIGNA", "UHC", "MEDICARE"]),
                "plan_id": random.choice(["PPO", "HMO", "EPO", "HDHP"]),
                "coverage_start": start.isoformat(),
                "coverage_end": end.isoformat(),
                "member_status": random.choice(["ACTIVE", "ACTIVE", "TERMINATED"]),
            }
        )
    df = pd.DataFrame(rows)

    # Intentional issues
    df.loc[4, "patient_id"] = "P99999"  # missing patient FK
    df.loc[7, "coverage_end"] = "2023-01-01"  # end before start for likely 2024/2025 start
    df.loc[11, "payer_id"] = ""  # missing payer
    df.loc[17, "member_status"] = "UNKNOWN"  # invalid status
    return df


def generate_claims(patients: pd.DataFrame, providers: pd.DataFrame, eligibility: pd.DataFrame, n: int = 300) -> pd.DataFrame:
    patient_ids = patients["patient_id"].drop_duplicates().tolist()
    provider_ids = providers["provider_id"].tolist()
    valid_eligibility = eligibility[eligibility["patient_id"].isin(patient_ids)].copy()
    rows = []
    for i in range(1, n + 1):
        elig_row = valid_eligibility.sample(1, random_state=1000 + i).iloc[0]
        patient_id = elig_row["patient_id"]
        start = date.fromisoformat(str(elig_row["coverage_start"]))
        end = date.fromisoformat(str(elig_row["coverage_end"]))
        if end <= start:
            end = start + timedelta(days=90)
        service_date = start + timedelta(days=random.randint(0, max(1, min((end - start).days, 320))))
        status = random.choice(["PAID", "PAID", "DENIED", "PENDING"])
        paid_date = service_date + timedelta(days=random.randint(5, 60))
        billed = round(random.uniform(75, 2500), 2)
        allowed = round(billed * random.uniform(0.45, 0.95), 2)
        if status == "DENIED":
            paid = 0.0
        elif status == "PENDING":
            paid = 0.0
            paid_date = ""
        else:
            paid = round(allowed * random.uniform(0.2, 1.0), 2)
        rows.append(
            {
                "claim_id": f"C{i:06d}",
                "patient_id": patient_id,
                "provider_id": random.choice(provider_ids),
                "service_date": service_date.isoformat(),
                "paid_date": paid_date if isinstance(paid_date, str) else paid_date.isoformat(),
                "diagnosis_code": random.choice(VALID_ICD10),
                "procedure_code": random.choice(VALID_CPT),
                "billed_amount": billed,
                "allowed_amount": allowed,
                "paid_amount": paid,
                "claim_status": status,
                "source_system": random.choice(["EPIC", "CERNER", "CLAIMS_X12"]),
            }
        )
    df = pd.DataFrame(rows)

    # Intentional issues for the demo drill-down.
    df.loc[1, "claim_id"] = df.loc[0, "claim_id"]  # duplicate claim id
    df.loc[5, "patient_id"] = "P88888"  # missing patient FK
    df.loc[9, "provider_id"] = "PR9999"  # missing provider FK
    df.loc[14, "diagnosis_code"] = "BADCODE"  # invalid ICD-10
    df.loc[19, "procedure_code"] = "ABCDE"  # invalid CPT
    df.loc[23, "billed_amount"] = -120.00  # negative billed
    df.loc[28, "paid_amount"] = 9999.00  # paid greater than allowed
    df.loc[33, "paid_date"] = "2022-01-01"  # paid before service date
    df.loc[37, "claim_status"] = "CLOSED"  # invalid status
    df.loc[42, "source_system"] = ""  # missing source
    df.loc[49, "patient_id"] = "P99999"  # no patient / no eligibility
    return df

def write_duckdb() -> None:
    con = duckdb.connect(DB_PATH)
    for name in ["patients", "providers", "eligibility", "claims"]:
        path = os.path.join(RAW_DIR, f"{name}.csv")
        con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM read_csv_auto('{path}')")
    con.close()


def main() -> None:
    make_dirs()
    patients = generate_patients()
    providers = generate_providers()
    eligibility = generate_eligibility(patients)
    claims = generate_claims(patients, providers, eligibility)

    patients.to_csv(os.path.join(RAW_DIR, "patients.csv"), index=False)
    providers.to_csv(os.path.join(RAW_DIR, "providers.csv"), index=False)
    eligibility.to_csv(os.path.join(RAW_DIR, "eligibility.csv"), index=False)
    claims.to_csv(os.path.join(RAW_DIR, "claims.csv"), index=False)
    write_duckdb()
    print("Synthetic healthcare data created in data/raw and data/warehouse/healthcare.duckdb")


if __name__ == "__main__":
    main()
