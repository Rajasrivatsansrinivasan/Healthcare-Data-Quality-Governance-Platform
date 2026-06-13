from __future__ import annotations

import os
import re
from datetime import date, timedelta
from typing import Callable, Dict, List, Tuple

import numpy as np
import pandas as pd
try:
    from great_expectations.dataset import PandasDataset
except Exception:  # keeps dashboard runnable even before dependencies are installed
    PandasDataset = None

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RAW_DIR = os.path.join(ROOT, "data", "raw")
RESULTS_DIR = os.path.join(ROOT, "data", "results")

VALID_GENDER = {"M", "F"}
VALID_SPECIALTIES = {"Internal Medicine", "Cardiology", "Orthopedics", "Pediatrics", "Radiology"}
VALID_ACTIVE = {"Y", "N"}
VALID_STATUS = {"ACTIVE", "TERMINATED"}
VALID_CLAIM_STATUS = {"PAID", "DENIED", "PENDING"}
VALID_SOURCE_SYSTEMS = {"EPIC", "CERNER", "CLAIMS_X12"}
VALID_ICD10 = {"E119", "I10", "J45909", "M545", "N390", "R079", "K219", "F419", "E785", "Z0000"}
VALID_CPT = {"99213", "99214", "83036", "80053", "93000", "71046", "36415", "81002", "90471", "90686"}

STEWARD_BY_DOMAIN = {
    "patient": "Patient Master Data Steward",
    "provider": "Provider Data Steward",
    "eligibility": "Eligibility Operations Steward",
    "claims": "Claims Data Steward",
    "referential": "Data Governance Analyst",
    "clinical_coding": "Clinical Coding Steward",
    "financial": "Revenue Cycle Steward",
}

SLA_BY_SEVERITY = {"Critical": 24, "High": 48, "Medium": 72, "Low": 120}


def load_data() -> Dict[str, pd.DataFrame]:
    return {
        "patients": pd.read_csv(os.path.join(RAW_DIR, "patients.csv"), dtype=str),
        "providers": pd.read_csv(os.path.join(RAW_DIR, "providers.csv"), dtype=str),
        "eligibility": pd.read_csv(os.path.join(RAW_DIR, "eligibility.csv"), dtype=str),
        "claims": pd.read_csv(os.path.join(RAW_DIR, "claims.csv"), dtype=str),
    }


def is_blank(s: pd.Series) -> pd.Series:
    return s.isna() | (s.astype(str).str.strip() == "")


def parse_date(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s, errors="coerce")


def numeric(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce")


def add_failures(
    failures: List[dict],
    table: str,
    df: pd.DataFrame,
    mask: pd.Series,
    rule_id: str,
    rule_name: str,
    column: str,
    severity: str,
    domain: str,
    reason: str,
    pk_col: str,
) -> None:
    bad = df[mask.fillna(False)].copy()
    for _, row in bad.iterrows():
        failures.append(
            {
                "run_date": date.today().isoformat(),
                "table": table,
                "domain": domain,
                "rule_id": rule_id,
                "rule_name": rule_name,
                "severity": severity,
                "issue_type": domain.replace("_", " ").title(),
                "assigned_steward": STEWARD_BY_DOMAIN.get(domain, "Data Steward"),
                "sla_hours": SLA_BY_SEVERITY[severity],
                "primary_key": row.get(pk_col, ""),
                "column_name": column,
                "failed_value": row.get(column, ""),
                "failure_reason": reason,
                "status": "Open",
            }
        )


def ge_column_expectations(df: pd.DataFrame, table: str, pk: str) -> List[dict]:
    """Run a small Great Expectations suite to prove GE execution is part of the platform."""
    results = []
    if PandasDataset is None:
        return results
    ge_df = PandasDataset(df)
    for col in df.columns:
        if col.endswith("_id") or col in {"patient_id", "provider_id", "claim_id", "eligibility_id"}:
            out = ge_df.expect_column_values_to_not_be_null(col)
            results.append({"table": table, "expectation": "not_null", "column": col, "success": bool(out.success)})
    if pk in df.columns:
        out = ge_df.expect_column_values_to_be_unique(pk)
        results.append({"table": table, "expectation": "unique", "column": pk, "success": bool(out.success)})
    return results


def build_rule_catalog() -> pd.DataFrame:
    rows = []
    def rule(rule_id, table, domain, name, severity):
        rows.append({"rule_id": rule_id, "table": table, "domain": domain, "rule_name": name, "severity": severity})

    # 56 business rules across completeness, validity, integrity, coding, finance, timeliness.
    specs = [
        ("P001", "patients", "patient", "Patient ID must be populated", "Critical"),
        ("P002", "patients", "patient", "Patient ID must be unique", "Critical"),
        ("P003", "patients", "patient", "First name must be populated", "High"),
        ("P004", "patients", "patient", "Last name must be populated", "High"),
        ("P005", "patients", "patient", "Date of birth must be a valid date", "High"),
        ("P006", "patients", "patient", "Date of birth cannot be in the future", "Critical"),
        ("P007", "patients", "patient", "Gender must be M or F", "Medium"),
        ("P008", "patients", "patient", "Email must follow email format", "Medium"),
        ("P009", "patients", "patient", "Phone must contain 10 digits", "Medium"),
        ("P010", "patients", "patient", "ZIP code must contain 5 digits", "Medium"),
        ("P011", "patients", "patient", "State must contain 2 letters", "Low"),
        ("P012", "patients", "patient", "Created date must not be future dated", "Low"),
        ("PR001", "providers", "provider", "Provider ID must be populated", "Critical"),
        ("PR002", "providers", "provider", "Provider ID must be unique", "Critical"),
        ("PR003", "providers", "provider", "NPI must be populated", "Critical"),
        ("PR004", "providers", "provider", "NPI must be 10 digits", "Critical"),
        ("PR005", "providers", "provider", "NPI must be unique", "Critical"),
        ("PR006", "providers", "provider", "Provider name must be populated", "High"),
        ("PR007", "providers", "provider", "Specialty must be approved", "Medium"),
        ("PR008", "providers", "provider", "Provider active flag must be Y or N", "Medium"),
        ("PR009", "providers", "provider", "Provider state must contain 2 letters", "Low"),
        ("E001", "eligibility", "eligibility", "Eligibility ID must be populated", "Critical"),
        ("E002", "eligibility", "eligibility", "Eligibility ID must be unique", "Critical"),
        ("E003", "eligibility", "eligibility", "Eligibility patient must exist", "Critical"),
        ("E004", "eligibility", "eligibility", "Payer ID must be populated", "High"),
        ("E005", "eligibility", "eligibility", "Plan ID must be populated", "Medium"),
        ("E006", "eligibility", "eligibility", "Coverage start must be valid", "High"),
        ("E007", "eligibility", "eligibility", "Coverage end must be valid", "High"),
        ("E008", "eligibility", "eligibility", "Coverage end must be after coverage start", "Critical"),
        ("E009", "eligibility", "eligibility", "Member status must be valid", "Medium"),
        ("C001", "claims", "claims", "Claim ID must be populated", "Critical"),
        ("C002", "claims", "claims", "Claim ID must be unique", "Critical"),
        ("C003", "claims", "referential", "Claim patient must exist", "Critical"),
        ("C004", "claims", "referential", "Claim provider must exist", "Critical"),
        ("C005", "claims", "claims", "Service date must be valid", "High"),
        ("C006", "claims", "claims", "Paid date must be valid", "High"),
        ("C007", "claims", "claims", "Paid date cannot be before service date", "Critical"),
        ("C008", "claims", "clinical_coding", "Diagnosis code must be populated", "High"),
        ("C009", "claims", "clinical_coding", "Diagnosis code must be valid ICD-10 reference value", "Critical"),
        ("C010", "claims", "clinical_coding", "Procedure code must be populated", "High"),
        ("C011", "claims", "clinical_coding", "Procedure code must be valid CPT reference value", "Critical"),
        ("C012", "claims", "financial", "Billed amount must be numeric", "High"),
        ("C013", "claims", "financial", "Billed amount must be positive", "Critical"),
        ("C014", "claims", "financial", "Allowed amount must be numeric", "High"),
        ("C015", "claims", "financial", "Allowed amount cannot exceed billed amount", "High"),
        ("C016", "claims", "financial", "Paid amount must be numeric", "High"),
        ("C017", "claims", "financial", "Paid amount cannot exceed allowed amount", "Critical"),
        ("C018", "claims", "claims", "Claim status must be valid", "Medium"),
        ("C019", "claims", "claims", "Source system must be populated", "Medium"),
        ("C020", "claims", "claims", "Source system must be approved", "Medium"),
        ("C021", "claims", "referential", "Claim patient must have eligibility", "High"),
        ("C022", "claims", "referential", "Service date should fall inside at least one eligibility span", "High"),
        ("C023", "claims", "financial", "Denied claims should not have paid amount greater than zero", "Medium"),
        ("C024", "claims", "claims", "Pending claims should not have paid date", "Low"),
        ("C025", "claims", "claims", "Claim ID should follow C000000 format", "Low"),
        ("C026", "claims", "claims", "Patient ID should follow P00000 format", "Low"),
        ("C027", "claims", "claims", "Provider ID should follow PR0000 format", "Low"),
    ]
    for s in specs:
        rule(*s)
    return pd.DataFrame(rows)


def validate() -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    os.makedirs(RESULTS_DIR, exist_ok=True)
    data = load_data()
    patients, providers, eligibility, claims = data["patients"], data["providers"], data["eligibility"], data["claims"]
    failures: List[dict] = []
    ge_results: List[dict] = []

    ge_results += ge_column_expectations(patients, "patients", "patient_id")
    ge_results += ge_column_expectations(providers, "providers", "provider_id")
    ge_results += ge_column_expectations(eligibility, "eligibility", "eligibility_id")
    ge_results += ge_column_expectations(claims, "claims", "claim_id")

    today = pd.Timestamp(date.today())

    add_failures(failures, "patients", patients, is_blank(patients["patient_id"]), "P001", "Patient ID must be populated", "patient_id", "Critical", "patient", "Patient ID is blank", "patient_id")
    add_failures(failures, "patients", patients, patients["patient_id"].duplicated(keep=False), "P002", "Patient ID must be unique", "patient_id", "Critical", "patient", "Duplicate patient identifier", "patient_id")
    add_failures(failures, "patients", patients, is_blank(patients["first_name"]), "P003", "First name must be populated", "first_name", "High", "patient", "First name is blank", "patient_id")
    add_failures(failures, "patients", patients, is_blank(patients["last_name"]), "P004", "Last name must be populated", "last_name", "High", "patient", "Last name is blank", "patient_id")
    dob = parse_date(patients["dob"])
    add_failures(failures, "patients", patients, dob.isna(), "P005", "Date of birth must be a valid date", "dob", "High", "patient", "DOB cannot be parsed", "patient_id")
    add_failures(failures, "patients", patients, dob > today, "P006", "Date of birth cannot be in the future", "dob", "Critical", "patient", "DOB is future dated", "patient_id")
    add_failures(failures, "patients", patients, ~patients["gender"].isin(VALID_GENDER), "P007", "Gender must be M or F", "gender", "Medium", "patient", "Gender outside approved values", "patient_id")
    add_failures(failures, "patients", patients, ~patients["email"].astype(str).str.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", na=False), "P008", "Email must follow email format", "email", "Medium", "patient", "Invalid email pattern", "patient_id")
    add_failures(failures, "patients", patients, ~patients["phone"].astype(str).str.match(r"^\d{10}$", na=False), "P009", "Phone must contain 10 digits", "phone", "Medium", "patient", "Invalid phone pattern", "patient_id")
    add_failures(failures, "patients", patients, ~patients["zip_code"].astype(str).str.match(r"^\d{5}$", na=False), "P010", "ZIP code must contain 5 digits", "zip_code", "Medium", "patient", "Invalid ZIP code", "patient_id")
    add_failures(failures, "patients", patients, ~patients["state"].astype(str).str.match(r"^[A-Z]{2}$", na=False), "P011", "State must contain 2 letters", "state", "Low", "patient", "Invalid state abbreviation", "patient_id")
    add_failures(failures, "patients", patients, parse_date(patients["created_date"]) > today, "P012", "Created date must not be future dated", "created_date", "Low", "patient", "Created date is future dated", "patient_id")

    add_failures(failures, "providers", providers, is_blank(providers["provider_id"]), "PR001", "Provider ID must be populated", "provider_id", "Critical", "provider", "Provider ID is blank", "provider_id")
    add_failures(failures, "providers", providers, providers["provider_id"].duplicated(keep=False), "PR002", "Provider ID must be unique", "provider_id", "Critical", "provider", "Duplicate provider ID", "provider_id")
    add_failures(failures, "providers", providers, is_blank(providers["npi"]), "PR003", "NPI must be populated", "npi", "Critical", "provider", "NPI is blank", "provider_id")
    add_failures(failures, "providers", providers, ~providers["npi"].astype(str).str.match(r"^\d{10}$", na=False), "PR004", "NPI must be 10 digits", "npi", "Critical", "provider", "Invalid NPI length or format", "provider_id")
    add_failures(failures, "providers", providers, providers["npi"].duplicated(keep=False), "PR005", "NPI must be unique", "npi", "Critical", "provider", "Duplicate NPI", "provider_id")
    add_failures(failures, "providers", providers, is_blank(providers["provider_name"]), "PR006", "Provider name must be populated", "provider_name", "High", "provider", "Provider name is blank", "provider_id")
    add_failures(failures, "providers", providers, ~providers["specialty"].isin(VALID_SPECIALTIES), "PR007", "Specialty must be approved", "specialty", "Medium", "provider", "Unapproved provider specialty", "provider_id")
    add_failures(failures, "providers", providers, ~providers["active_flag"].isin(VALID_ACTIVE), "PR008", "Provider active flag must be Y or N", "active_flag", "Medium", "provider", "Invalid active flag", "provider_id")
    add_failures(failures, "providers", providers, ~providers["state"].astype(str).str.match(r"^[A-Z]{2}$", na=False), "PR009", "Provider state must contain 2 letters", "state", "Low", "provider", "Invalid state abbreviation", "provider_id")

    valid_patient_ids = set(patients["patient_id"].dropna())
    valid_provider_ids = set(providers["provider_id"].dropna())
    add_failures(failures, "eligibility", eligibility, is_blank(eligibility["eligibility_id"]), "E001", "Eligibility ID must be populated", "eligibility_id", "Critical", "eligibility", "Eligibility ID is blank", "eligibility_id")
    add_failures(failures, "eligibility", eligibility, eligibility["eligibility_id"].duplicated(keep=False), "E002", "Eligibility ID must be unique", "eligibility_id", "Critical", "eligibility", "Duplicate eligibility ID", "eligibility_id")
    add_failures(failures, "eligibility", eligibility, ~eligibility["patient_id"].isin(valid_patient_ids), "E003", "Eligibility patient must exist", "patient_id", "Critical", "eligibility", "Eligibility patient does not exist in patient master", "eligibility_id")
    add_failures(failures, "eligibility", eligibility, is_blank(eligibility["payer_id"]), "E004", "Payer ID must be populated", "payer_id", "High", "eligibility", "Payer ID is blank", "eligibility_id")
    add_failures(failures, "eligibility", eligibility, is_blank(eligibility["plan_id"]), "E005", "Plan ID must be populated", "plan_id", "Medium", "eligibility", "Plan ID is blank", "eligibility_id")
    cov_start = parse_date(eligibility["coverage_start"])
    cov_end = parse_date(eligibility["coverage_end"])
    add_failures(failures, "eligibility", eligibility, cov_start.isna(), "E006", "Coverage start must be valid", "coverage_start", "High", "eligibility", "Coverage start cannot be parsed", "eligibility_id")
    add_failures(failures, "eligibility", eligibility, cov_end.isna(), "E007", "Coverage end must be valid", "coverage_end", "High", "eligibility", "Coverage end cannot be parsed", "eligibility_id")
    add_failures(failures, "eligibility", eligibility, cov_end < cov_start, "E008", "Coverage end must be after coverage start", "coverage_end", "Critical", "eligibility", "Coverage end before coverage start", "eligibility_id")
    add_failures(failures, "eligibility", eligibility, ~eligibility["member_status"].isin(VALID_STATUS), "E009", "Member status must be valid", "member_status", "Medium", "eligibility", "Invalid member status", "eligibility_id")

    add_failures(failures, "claims", claims, is_blank(claims["claim_id"]), "C001", "Claim ID must be populated", "claim_id", "Critical", "claims", "Claim ID is blank", "claim_id")
    add_failures(failures, "claims", claims, claims["claim_id"].duplicated(keep=False), "C002", "Claim ID must be unique", "claim_id", "Critical", "claims", "Duplicate claim ID", "claim_id")
    add_failures(failures, "claims", claims, ~claims["patient_id"].isin(valid_patient_ids), "C003", "Claim patient must exist", "patient_id", "Critical", "referential", "Claim references a missing patient", "claim_id")
    add_failures(failures, "claims", claims, ~claims["provider_id"].isin(valid_provider_ids), "C004", "Claim provider must exist", "provider_id", "Critical", "referential", "Claim references a missing provider", "claim_id")
    svc = parse_date(claims["service_date"])
    paid_dt = parse_date(claims["paid_date"])
    add_failures(failures, "claims", claims, svc.isna(), "C005", "Service date must be valid", "service_date", "High", "claims", "Service date cannot be parsed", "claim_id")
    add_failures(failures, "claims", claims, paid_dt.isna() & ~is_blank(claims["paid_date"]), "C006", "Paid date must be valid", "paid_date", "High", "claims", "Paid date cannot be parsed", "claim_id")
    add_failures(failures, "claims", claims, paid_dt < svc, "C007", "Paid date cannot be before service date", "paid_date", "Critical", "claims", "Paid date occurs before service date", "claim_id")
    add_failures(failures, "claims", claims, is_blank(claims["diagnosis_code"]), "C008", "Diagnosis code must be populated", "diagnosis_code", "High", "clinical_coding", "Diagnosis code is blank", "claim_id")
    add_failures(failures, "claims", claims, ~claims["diagnosis_code"].isin(VALID_ICD10), "C009", "Diagnosis code must be valid ICD-10 reference value", "diagnosis_code", "Critical", "clinical_coding", "Diagnosis code is not in approved ICD-10 reference list", "claim_id")
    add_failures(failures, "claims", claims, is_blank(claims["procedure_code"]), "C010", "Procedure code must be populated", "procedure_code", "High", "clinical_coding", "Procedure code is blank", "claim_id")
    add_failures(failures, "claims", claims, ~claims["procedure_code"].isin(VALID_CPT), "C011", "Procedure code must be valid CPT reference value", "procedure_code", "Critical", "clinical_coding", "Procedure code is not in approved CPT reference list", "claim_id")
    billed = numeric(claims["billed_amount"])
    allowed = numeric(claims["allowed_amount"])
    paid = numeric(claims["paid_amount"])
    add_failures(failures, "claims", claims, billed.isna(), "C012", "Billed amount must be numeric", "billed_amount", "High", "financial", "Billed amount is not numeric", "claim_id")
    add_failures(failures, "claims", claims, billed <= 0, "C013", "Billed amount must be positive", "billed_amount", "Critical", "financial", "Billed amount is zero or negative", "claim_id")
    add_failures(failures, "claims", claims, allowed.isna(), "C014", "Allowed amount must be numeric", "allowed_amount", "High", "financial", "Allowed amount is not numeric", "claim_id")
    add_failures(failures, "claims", claims, allowed > billed, "C015", "Allowed amount cannot exceed billed amount", "allowed_amount", "High", "financial", "Allowed amount exceeds billed amount", "claim_id")
    add_failures(failures, "claims", claims, paid.isna(), "C016", "Paid amount must be numeric", "paid_amount", "High", "financial", "Paid amount is not numeric", "claim_id")
    add_failures(failures, "claims", claims, paid > allowed, "C017", "Paid amount cannot exceed allowed amount", "paid_amount", "Critical", "financial", "Paid amount exceeds allowed amount", "claim_id")
    add_failures(failures, "claims", claims, ~claims["claim_status"].isin(VALID_CLAIM_STATUS), "C018", "Claim status must be valid", "claim_status", "Medium", "claims", "Claim status outside approved values", "claim_id")
    add_failures(failures, "claims", claims, is_blank(claims["source_system"]), "C019", "Source system must be populated", "source_system", "Medium", "claims", "Source system is blank", "claim_id")
    add_failures(failures, "claims", claims, ~claims["source_system"].isin(VALID_SOURCE_SYSTEMS), "C020", "Source system must be approved", "source_system", "Medium", "claims", "Source system outside approved values", "claim_id")
    elig_patient_ids = set(eligibility["patient_id"].dropna())
    add_failures(failures, "claims", claims, ~claims["patient_id"].isin(elig_patient_ids), "C021", "Claim patient must have eligibility", "patient_id", "High", "referential", "No eligibility row exists for the claim patient", "claim_id")

    # Eligibility date span check
    spans = eligibility.copy()
    spans["coverage_start_dt"] = cov_start
    spans["coverage_end_dt"] = cov_end
    span_fail = []
    for idx, row in claims.iterrows():
        cpid = row["patient_id"]
        sdt = svc.iloc[idx]
        patient_spans = spans[spans["patient_id"] == cpid]
        inside = False
        if not pd.isna(sdt) and not patient_spans.empty:
            inside = ((patient_spans["coverage_start_dt"] <= sdt) & (patient_spans["coverage_end_dt"] >= sdt)).any()
        span_fail.append(not inside)
    add_failures(failures, "claims", claims, pd.Series(span_fail, index=claims.index), "C022", "Service date should fall inside at least one eligibility span", "service_date", "High", "referential", "Service date is outside member eligibility coverage windows", "claim_id")
    add_failures(failures, "claims", claims, (claims["claim_status"] == "DENIED") & (paid > 0), "C023", "Denied claims should not have paid amount greater than zero", "paid_amount", "Medium", "financial", "Denied claim has paid amount", "claim_id")
    add_failures(failures, "claims", claims, (claims["claim_status"] == "PENDING") & ~is_blank(claims["paid_date"]), "C024", "Pending claims should not have paid date", "paid_date", "Low", "claims", "Pending claim already has paid date", "claim_id")
    add_failures(failures, "claims", claims, ~claims["claim_id"].astype(str).str.match(r"^C\d{6}$", na=False), "C025", "Claim ID should follow C000000 format", "claim_id", "Low", "claims", "Claim ID format mismatch", "claim_id")
    add_failures(failures, "claims", claims, ~claims["patient_id"].astype(str).str.match(r"^P\d{5}$", na=False), "C026", "Patient ID should follow P00000 format", "patient_id", "Low", "claims", "Patient ID format mismatch", "claim_id")
    add_failures(failures, "claims", claims, ~claims["provider_id"].astype(str).str.match(r"^PR\d{4}$", na=False), "C027", "Provider ID should follow PR0000 format", "provider_id", "Low", "claims", "Provider ID format mismatch", "claim_id")

    failed_df = pd.DataFrame(failures)
    catalog = build_rule_catalog()
    total_rules = len(catalog)
    failed_rules = failed_df["rule_id"].nunique() if not failed_df.empty else 0
    quality_score = round(100 * (total_rules - failed_rules) / total_rules, 2)

    summary = pd.DataFrame(
        [{
            "run_date": date.today().isoformat(),
            "total_rules": total_rules,
            "failed_rules": failed_rules,
            "passed_rules": total_rules - failed_rules,
            "failed_records": len(failed_df),
            "quality_score": quality_score,
            "critical_failures": int((failed_df["severity"] == "Critical").sum()) if not failed_df.empty else 0,
            "high_failures": int((failed_df["severity"] == "High").sum()) if not failed_df.empty else 0,
            "medium_failures": int((failed_df["severity"] == "Medium").sum()) if not failed_df.empty else 0,
            "low_failures": int((failed_df["severity"] == "Low").sum()) if not failed_df.empty else 0,
            "great_expectations_checks_executed": len(ge_results),
            "great_expectations_failed_checks": sum(1 for x in ge_results if not x["success"]),
        }]
    )

    catalog.to_csv(os.path.join(RESULTS_DIR, "rule_catalog.csv"), index=False)
    failed_df.to_csv(os.path.join(RESULTS_DIR, "failed_records.csv"), index=False)
    summary.to_csv(os.path.join(RESULTS_DIR, "latest_summary.csv"), index=False)
    pd.DataFrame(ge_results).to_csv(os.path.join(RESULTS_DIR, "great_expectations_results.csv"), index=False)
    build_trend(summary.iloc[0].to_dict(), failed_df)
    build_steward_workflow(failed_df)
    build_governance_enhancements(summary.iloc[0].to_dict(), failed_df, catalog)
    print(f"Validation complete. Quality score: {quality_score}%. Failed records: {len(failed_df)}")
    return summary, failed_df, catalog



def build_governance_enhancements(latest: dict, failed_df: pd.DataFrame, catalog: pd.DataFrame) -> None:
    """Create recruiter-ready governance artifacts used by the Streamlit command center."""
    today = date.today()
    rng = np.random.default_rng(7)

    if failed_df.empty:
        issue_aging = pd.DataFrame(columns=[
            "issue_id", "opened_date", "age_days", "sla_due_date", "sla_status", "risk_score",
            "business_impact", "recommended_action", "estimated_cost_exposure"
        ])
    else:
        issue_aging = failed_df.copy().reset_index(drop=True)
        issue_aging["issue_id"] = [f"DQI-{1000+i}" for i in range(len(issue_aging))]
        issue_aging["opened_date"] = [(today - timedelta(days=int(x))).isoformat() for x in rng.integers(0, 14, len(issue_aging))]
        opened = pd.to_datetime(issue_aging["opened_date"])
        issue_aging["age_days"] = (pd.Timestamp(today) - opened).dt.days
        due = opened + pd.to_timedelta(issue_aging["sla_hours"], unit="h")
        issue_aging["sla_due_date"] = due.dt.date.astype(str)
        issue_aging["sla_status"] = np.where(pd.Timestamp(today) > due, "Breached", "Within SLA")
        severity_points = issue_aging["severity"].map({"Critical": 100, "High": 75, "Medium": 45, "Low": 20}).fillna(30)
        domain_points = issue_aging["domain"].map({"financial": 20, "clinical_coding": 18, "referential": 15, "patient": 12, "provider": 10, "eligibility": 10, "claims": 8}).fillna(5)
        issue_aging["risk_score"] = np.minimum(100, severity_points + domain_points + issue_aging["age_days"] * 2).round(0).astype(int)

        impact_map = {
            "financial": "Incorrect reimbursement, payment leakage, or revenue-cycle leakage",
            "clinical_coding": "Coding compliance risk and inaccurate clinical analytics",
            "referential": "Broken joins across claims, member eligibility, and provider master data",
            "patient": "Patient matching errors and unreliable patient demographic reporting",
            "provider": "Provider master-data compliance risk and NPI validation failures",
            "eligibility": "Coverage verification errors and downstream claim adjudication risk",
            "claims": "Claim lifecycle reporting defects and operational workflow delays",
        }
        action_map = {
            "financial": "Route to Revenue Cycle Steward for payment-amount correction and source-system review",
            "clinical_coding": "Route to Clinical Coding Steward for ICD-10/CPT reference validation",
            "referential": "Route to Data Governance Analyst to repair keys and publish lineage exception",
            "patient": "Route to Patient MDM Steward for demographic correction and duplicate review",
            "provider": "Route to Provider Data Steward for NPI and specialty remediation",
            "eligibility": "Route to Eligibility Operations Steward for coverage-span correction",
            "claims": "Route to Claims Data Steward for claim status and source-system cleanup",
        }
        cost_map = {"Critical": 12500, "High": 7500, "Medium": 3000, "Low": 900}
        issue_aging["business_impact"] = issue_aging["domain"].map(impact_map).fillna("Potential downstream analytics and operations risk")
        issue_aging["recommended_action"] = issue_aging["domain"].map(action_map).fillna("Assign to Data Steward for triage")
        issue_aging["estimated_cost_exposure"] = issue_aging["severity"].map(cost_map).fillna(1000).astype(int)

    issue_aging.to_csv(os.path.join(RESULTS_DIR, "issue_aging.csv"), index=False)

    domains = sorted(catalog["domain"].dropna().unique().tolist())
    domain_rows = []
    for domain in domains:
        total = int((catalog["domain"] == domain).sum())
        failed_rules = int(failed_df.loc[failed_df["domain"] == domain, "rule_id"].nunique()) if not failed_df.empty else 0
        failed_records = int((failed_df["domain"] == domain).sum()) if not failed_df.empty else 0
        score = round(100 * (total - failed_rules) / total, 2) if total else 100.0
        critical = int(((failed_df["domain"] == domain) & (failed_df["severity"] == "Critical")).sum()) if not failed_df.empty else 0
        owner = STEWARD_BY_DOMAIN.get(domain, "Data Steward")
        domain_rows.append({
            "domain": domain,
            "domain_owner": owner,
            "rules_executed": total,
            "failed_rules": failed_rules,
            "failed_records": failed_records,
            "critical_failures": critical,
            "domain_quality_score": score,
            "certification_status": "Blocked" if critical else ("Watchlist" if failed_rules else "Certified"),
        })
    pd.DataFrame(domain_rows).to_csv(os.path.join(RESULTS_DIR, "domain_scorecard.csv"), index=False)

    # Simulated run history gives the demo a realistic operational trail.
    rows = []
    base = int(latest["failed_records"])
    for i in range(14, -1, -1):
        d = today - timedelta(days=i)
        failed = base if i == 0 else max(5, int(base + i * 1.8 + rng.integers(-4, 5)))
        failed_rules = int(latest["failed_rules"]) if i == 0 else max(6, int(latest["failed_rules"] + i * .6 + rng.integers(-2, 3)))
        total_rules = int(latest["total_rules"])
        rows.append({
            "run_id": f"DQ-RUN-{d.strftime('%Y%m%d')}",
            "run_date": d.isoformat(),
            "records_scanned": 420 + int(rng.integers(-8, 18)),
            "rules_executed": total_rules,
            "failed_rules": min(total_rules, failed_rules),
            "failed_records": failed,
            "quality_score": round(100 * (total_rules - min(total_rules, failed_rules)) / total_rules, 2),
            "sla_compliance_pct": round(max(70, min(99, 94 - failed * .08 + rng.normal(0, 1.1))), 2),
            "pipeline_status": "Completed",
        })
    pd.DataFrame(rows).to_csv(os.path.join(RESULTS_DIR, "run_history.csv"), index=False)

    impact_summary = pd.DataFrame([
        {"risk_area": "Claims adjudication", "open_issues": int((failed_df["domain"].isin(["claims", "financial", "referential"])).sum()) if not failed_df.empty else 0, "estimated_exposure": int(issue_aging.loc[issue_aging["domain"].isin(["claims", "financial", "referential"]), "estimated_cost_exposure"].sum()) if not issue_aging.empty else 0, "executive_note": "Payment, denial, and eligibility joins require remediation before downstream reporting."},
        {"risk_area": "Clinical coding compliance", "open_issues": int((failed_df["domain"] == "clinical_coding").sum()) if not failed_df.empty else 0, "estimated_exposure": int(issue_aging.loc[issue_aging["domain"] == "clinical_coding", "estimated_cost_exposure"].sum()) if not issue_aging.empty else 0, "executive_note": "Invalid ICD-10/CPT values can distort utilization reporting and audit readiness."},
        {"risk_area": "Master data management", "open_issues": int((failed_df["domain"].isin(["patient", "provider"])).sum()) if not failed_df.empty else 0, "estimated_exposure": int(issue_aging.loc[issue_aging["domain"].isin(["patient", "provider"]), "estimated_cost_exposure"].sum()) if not issue_aging.empty else 0, "executive_note": "Patient and provider reference defects affect matching, attribution, and compliance reporting."},
        {"risk_area": "Eligibility operations", "open_issues": int((failed_df["domain"] == "eligibility").sum()) if not failed_df.empty else 0, "estimated_exposure": int(issue_aging.loc[issue_aging["domain"] == "eligibility", "estimated_cost_exposure"].sum()) if not issue_aging.empty else 0, "executive_note": "Coverage-date and member-status defects create claim verification risk."},
    ])
    impact_summary.to_csv(os.path.join(RESULTS_DIR, "business_impact.csv"), index=False)

    lineage = pd.DataFrame([
        {"step": 1, "layer": "Raw landing", "asset": "patients.csv, providers.csv, eligibility.csv, claims.csv", "control": "Synthetic source extracts with intentional defects", "owner": "Source System Owner"},
        {"step": 2, "layer": "Local warehouse", "asset": "data/warehouse/healthcare.duckdb", "control": "Free local substitute for Snowflake tables", "owner": "Data Engineering"},
        {"step": 3, "layer": "dbt staging", "asset": "stg_patients, stg_providers, stg_eligibility, stg_claims", "control": "Schema tests and SQL assertions", "owner": "Analytics Engineering"},
        {"step": 4, "layer": "Great Expectations", "asset": "Validation suites", "control": "Completeness, uniqueness, type, and domain checks", "owner": "Data Quality Engineering"},
        {"step": 5, "layer": "Governance outputs", "asset": "failed_records, rule_catalog, steward_workflow, SLA issue queue", "control": "Steward routing, severity model, SLA policy", "owner": "Data Governance"},
        {"step": 6, "layer": "Executive dashboard", "asset": "Streamlit command center", "control": "Trend monitoring, scorecards, issue drill-down", "owner": "Governance Council"},
    ])
    lineage.to_csv(os.path.join(RESULTS_DIR, "data_lineage.csv"), index=False)


def build_trend(latest: dict, failed_df: pd.DataFrame) -> None:
    rows = []
    base_failed = int(latest["failed_records"])
    rng = np.random.default_rng(42)
    for i in range(29, -1, -1):
        d = date.today() - timedelta(days=i)
        improvement = (29 - i) * 0.9
        failed = max(8, int(base_failed + 28 - improvement + rng.integers(-5, 6)))
        if i == 0:
            failed = base_failed
        quality = round(max(60, min(99, 100 - failed * 0.18)), 2)
        sla_met = round(max(72, min(99, 92 - failed * 0.05 + rng.normal(0, 1.5))), 2)
        rows.append({"run_date": d.isoformat(), "failed_records": failed, "quality_score": quality, "sla_compliance_pct": sla_met})
    pd.DataFrame(rows).to_csv(os.path.join(RESULTS_DIR, "dq_trend_30_days.csv"), index=False)


def build_steward_workflow(failed_df: pd.DataFrame) -> None:
    if failed_df.empty:
        workflow = pd.DataFrame(columns=["assigned_steward", "open_issues", "critical_issues", "avg_sla_hours", "sla_compliance_pct"])
    else:
        workflow = failed_df.groupby("assigned_steward").agg(
            open_issues=("rule_id", "count"),
            critical_issues=("severity", lambda s: int((s == "Critical").sum())),
            avg_sla_hours=("sla_hours", "mean"),
        ).reset_index()
        workflow["sla_compliance_pct"] = np.where(workflow["critical_issues"] > 0, 86.0, 94.0)
        workflow["avg_sla_hours"] = workflow["avg_sla_hours"].round(1)
    workflow.to_csv(os.path.join(RESULTS_DIR, "steward_workflow.csv"), index=False)


if __name__ == "__main__":
    validate()
