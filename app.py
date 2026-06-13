from __future__ import annotations

import os
import subprocess
import sys
from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = os.path.abspath(os.path.dirname(__file__))
RESULTS_DIR = os.path.join(ROOT, "data", "results")
RAW_DIR = os.path.join(ROOT, "data", "raw")

st.set_page_config(
    page_title="Healthcare Data Quality Governance Platform",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="expanded",
)

CUSTOM_CSS = """
<style>
.main .block-container {padding-top: 1.1rem; padding-bottom: 2rem; max-width: 1500px;}
[data-testid="stSidebar"] {background-color: #F8FAFC; border-right: 1px solid #E5E7EB;}
h1, h2, h3 {color: #1F2937;}
.header-title {color: #172033; font-weight: 750; margin-bottom: 0.15rem;}
.header-subtitle {color: #4B5563; margin-top: 0.2rem; max-width: 1100px;}
.summary-panel {
    background: #FFFFFF;
    border: 1px solid #D9E2EC;
    border-radius: 10px;
    padding: 18px 20px;
    margin-bottom: 12px;
    box-shadow: 0 1px 2px rgba(16, 24, 40, 0.05);
}
.control-note {
    background: #FFFFFF;
    border: 1px solid #E5E7EB;
    border-radius: 8px;
    padding: 10px 12px;
    color: #374151;
    font-size: 0.92rem;
}
.small-muted {color: #6B7280; font-size: 0.9rem;}
.stTabs [data-baseweb="tab-list"] {gap: 14px;}
.stTabs [data-baseweb="tab"] {height: 44px; padding: 0 16px; background-color: #FFFFFF; border: 1px solid #E5E7EB; border-radius: 8px 8px 0 0;}
.stTabs [aria-selected="true"] {border-bottom: 3px solid #2563EB;}
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def ensure_files() -> None:
    latest = os.path.join(RESULTS_DIR, "latest_summary.csv")
    required = [
        "issue_aging.csv", "domain_scorecard.csv", "run_history.csv",
        "business_impact.csv", "data_lineage.csv"
    ]
    missing_enhancements = any(not os.path.exists(os.path.join(RESULTS_DIR, f)) for f in required)
    if not os.path.exists(latest) or missing_enhancements:
        subprocess.run([sys.executable, os.path.join(ROOT, "src", "generate_synthetic_data.py")], check=True)
        subprocess.run([sys.executable, os.path.join(ROOT, "src", "run_quality_checks.py")], check=True)


def run_validation() -> None:
    subprocess.run([sys.executable, os.path.join(ROOT, "src", "generate_synthetic_data.py")], check=True)
    subprocess.run([sys.executable, os.path.join(ROOT, "src", "run_quality_checks.py")], check=True)


def load_csv(name: str) -> pd.DataFrame:
    path = os.path.join(RESULTS_DIR, name)
    if os.path.exists(path):
        return pd.read_csv(path)
    return pd.DataFrame()


def severity_rank(sev: str) -> int:
    return {"Critical": 1, "High": 2, "Medium": 3, "Low": 4}.get(str(sev), 9)


def fig_layout(fig, height: int = 340):
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=25, b=10),
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(size=12),
        legend_title_text="",
    )
    fig.update_xaxes(showgrid=True, gridcolor="#EEF2F7")
    fig.update_yaxes(showgrid=True, gridcolor="#EEF2F7")
    return fig


def kpi_row(summary: pd.DataFrame, issue_aging: pd.DataFrame) -> None:
    if summary.empty:
        st.warning("Validation summary is not available. Run the pipeline from the sidebar.")
        return
    s = summary.iloc[0]
    breached = int((issue_aging["sla_status"] == "Breached").sum()) if not issue_aging.empty and "sla_status" in issue_aging else 0
    exposure = int(issue_aging["estimated_cost_exposure"].sum()) if not issue_aging.empty and "estimated_cost_exposure" in issue_aging else 0
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Quality score", f"{s['quality_score']}%")
    c2.metric("Rules executed", int(s["total_rules"]))
    c3.metric("Failed rules", int(s["failed_rules"]))
    c4.metric("Failed records", int(s["failed_records"]))
    c5.metric("SLA breaches", breached)
    c6.metric("Est. exposure", f"${exposure:,.0f}")


ensure_files()
summary = load_csv("latest_summary.csv")
failures = load_csv("failed_records.csv")
catalog = load_csv("rule_catalog.csv")
trend = load_csv("dq_trend_30_days.csv")
workflow = load_csv("steward_workflow.csv")
ge_results = load_csv("great_expectations_results.csv")
issue_aging = load_csv("issue_aging.csv")
domain_scorecard = load_csv("domain_scorecard.csv")
run_history = load_csv("run_history.csv")
business_impact = load_csv("business_impact.csv")
lineage = load_csv("data_lineage.csv")

# Join issue aging back to the failure queue for an enterprise-style issue-management view.
issue_queue = failures.copy()
if not failures.empty and not issue_aging.empty:
    add_cols = ["issue_id", "opened_date", "age_days", "sla_due_date", "sla_status", "risk_score", "business_impact", "recommended_action", "estimated_cost_exposure"]
    issue_queue = pd.concat([failures.reset_index(drop=True), issue_aging[add_cols].reset_index(drop=True)], axis=1)

st.markdown('<h1 class="header-title">Healthcare Data Quality and Governance Monitoring Platform</h1>', unsafe_allow_html=True)
st.markdown(
    '<p class="header-subtitle">Classic enterprise governance dashboard for synthetic healthcare data. It validates patient, provider, eligibility, and claims data using Great Expectations, dbt-style controls, stewardship routing, SLA monitoring, issue aging, lineage, and business-impact scoring.</p>',
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("Governance controls")
    if st.button("Run validation now", use_container_width=True):
        with st.spinner("Running data generation, validation rules, and governance scoring..."):
            run_validation()
        st.success("Validation completed.")
        st.rerun()

    st.markdown("<div class='control-note'>Use these filters to review the active issue queue and steward workload.</div>", unsafe_allow_html=True)
    st.divider()

    domain_options = ["All"] + sorted(issue_queue["domain"].dropna().unique().tolist()) if not issue_queue.empty else ["All"]
    severity_options = ["All", "Critical", "High", "Medium", "Low"]
    steward_options = ["All"] + sorted(issue_queue["assigned_steward"].dropna().unique().tolist()) if not issue_queue.empty else ["All"]
    sla_options = ["All"] + sorted(issue_queue["sla_status"].dropna().unique().tolist()) if not issue_queue.empty and "sla_status" in issue_queue else ["All"]
    rule_type_options = ["All"] + sorted(catalog["rule_type"].dropna().unique().tolist()) if not catalog.empty and "rule_type" in catalog else ["All"]

    domain_filter = st.selectbox("Domain", domain_options)
    severity_filter = st.selectbox("Severity", severity_options)
    steward_filter = st.selectbox("Assigned steward", steward_options)
    sla_filter = st.selectbox("SLA status", sla_options)
    rule_type_filter = st.selectbox("Rule type", rule_type_options)

filtered = issue_queue.copy()
if not filtered.empty:
    if domain_filter != "All":
        filtered = filtered[filtered["domain"] == domain_filter]
    if severity_filter != "All":
        filtered = filtered[filtered["severity"] == severity_filter]
    if steward_filter != "All":
        filtered = filtered[filtered["assigned_steward"] == steward_filter]
    if sla_filter != "All" and "sla_status" in filtered:
        filtered = filtered[filtered["sla_status"] == sla_filter]
    if rule_type_filter != "All" and not catalog.empty and "rule_type" in catalog:
        selected_rules = catalog.loc[catalog["rule_type"] == rule_type_filter, "rule_id"].tolist()
        filtered = filtered[filtered["rule_id"].isin(selected_rules)]
    filtered["severity_sort"] = filtered["severity"].map(severity_rank)
    sort_cols = ["severity_sort"]
    if "risk_score" in filtered:
        filtered = filtered.sort_values(sort_cols + ["risk_score"], ascending=[True, False]).drop(columns=["severity_sort"])
    else:
        filtered = filtered.sort_values(sort_cols + ["table", "rule_id"]).drop(columns=["severity_sort"])

kpi_row(summary, issue_aging)
st.divider()

tab_exec, tab_issues, tab_rules, tab_lineage, tab_data = st.tabs([
    "Executive command center",
    "Issue management",
    "Rule catalog and test results",
    "Lineage and architecture",
    "Synthetic data preview",
])

with tab_exec:
    st.subheader("Executive summary")
    if not summary.empty:
        s = summary.iloc[0]
        breached = int((issue_aging["sla_status"] == "Breached").sum()) if not issue_aging.empty and "sla_status" in issue_aging else 0
        high_risk = int((issue_aging["risk_score"] >= 90).sum()) if not issue_aging.empty and "risk_score" in issue_aging else 0
        st.markdown(
            f"<div class='summary-panel'>Latest validation run scanned synthetic healthcare master and transaction data on <b>{s['run_date']}</b>. "
            f"The platform executed <b>{int(s['total_rules'])}</b> governance controls and identified <b>{int(s['failed_records'])}</b> failed records across <b>{int(s['failed_rules'])}</b> failed rules. "
            f"There are <b>{breached}</b> SLA-breached items and <b>{high_risk}</b> high-risk records requiring steward attention.</div>",
            unsafe_allow_html=True,
        )

    c1, c2 = st.columns([1.25, 1])
    with c1:
        st.subheader("Quality score trend")
        if not trend.empty:
            fig = px.line(trend, x="run_date", y="quality_score", markers=True, labels={"run_date": "Run date", "quality_score": "Quality score"})
            st.plotly_chart(fig_layout(fig, 350), use_container_width=True)
    with c2:
        st.subheader("Domain scorecard")
        if not domain_scorecard.empty:
            score_cols = ["domain", "domain_owner", "rules_executed", "failed_rules", "failed_records", "domain_quality_score", "certification_status"]
            st.dataframe(domain_scorecard[score_cols], use_container_width=True, hide_index=True)

    c3, c4 = st.columns([1, 1])
    with c3:
        st.subheader("Failure distribution by domain")
        if not failures.empty:
            domain_counts = failures.groupby("domain").size().reset_index(name="failed_records")
            fig = px.bar(domain_counts, x="domain", y="failed_records", labels={"domain": "Domain", "failed_records": "Failed records"})
            st.plotly_chart(fig_layout(fig, 320), use_container_width=True)
    with c4:
        st.subheader("SLA compliance trend")
        if not trend.empty:
            fig = px.line(trend, x="run_date", y="sla_compliance_pct", markers=True, labels={"run_date": "Run date", "sla_compliance_pct": "SLA compliance %"})
            st.plotly_chart(fig_layout(fig, 320), use_container_width=True)

    st.subheader("Business impact summary")
    if not business_impact.empty:
        st.dataframe(business_impact, use_container_width=True, hide_index=True)

with tab_issues:
    st.subheader("Steward workload and SLA tracking")
    c1, c2 = st.columns([1.15, 1])
    with c1:
        if not workflow.empty:
            st.dataframe(workflow, use_container_width=True, hide_index=True)
    with c2:
        if not issue_aging.empty and "sla_status" in issue_aging:
            sla_counts = issue_aging.groupby("sla_status").size().reset_index(name="issues")
            fig = px.pie(sla_counts, names="sla_status", values="issues", hole=0.45)
            st.plotly_chart(fig_layout(fig, 305), use_container_width=True)

    st.subheader("Active failed-record drill-down")
    st.caption("This queue shows exactly which record failed, why it failed, the assigned steward, SLA status, risk score, and recommended remediation action.")
    if not filtered.empty:
        display_cols = [
            "issue_id", "table", "primary_key", "rule_id", "rule_name", "severity", "domain", "column_name", "failed_value",
            "failure_reason", "assigned_steward", "opened_date", "age_days", "sla_due_date", "sla_status", "risk_score", "recommended_action"
        ]
        display_cols = [c for c in display_cols if c in filtered.columns]
        st.dataframe(filtered[display_cols], use_container_width=True, hide_index=True)
        csv = filtered[display_cols].to_csv(index=False).encode("utf-8")
        st.download_button("Download filtered issue queue", data=csv, file_name="filtered_healthcare_dq_issues.csv", mime="text/csv")
    else:
        st.info("No failed records match the selected filters.")

    st.subheader("Issue aging and risk prioritization")
    if not issue_aging.empty:
        aging_cols = ["issue_id", "table", "primary_key", "rule_id", "severity", "domain", "age_days", "sla_status", "risk_score", "business_impact", "estimated_cost_exposure"]
        aging_cols = [c for c in aging_cols if c in issue_aging.columns]
        st.dataframe(issue_aging[aging_cols], use_container_width=True, hide_index=True)

with tab_rules:
    st.subheader("Rule catalog: 50 plus healthcare governance controls")
    st.caption("Rules cover completeness, uniqueness, format validity, referential integrity, clinical coding, financial logic, and operational workflow checks.")
    if not catalog.empty:
        st.dataframe(catalog, use_container_width=True, hide_index=True)

    c1, c2 = st.columns([1, 1])
    with c1:
        st.subheader("Rules by type")
        if not catalog.empty and "rule_type" in catalog:
            by_type = catalog.groupby("rule_type").size().reset_index(name="rules")
            fig = px.bar(by_type, x="rule_type", y="rules", labels={"rule_type": "Rule type", "rules": "Rules"})
            st.plotly_chart(fig_layout(fig, 320), use_container_width=True)
    with c2:
        st.subheader("Great Expectations execution results")
        if not ge_results.empty:
            st.dataframe(ge_results, use_container_width=True, hide_index=True)

    st.subheader("Daily run history")
    if not run_history.empty:
        st.dataframe(run_history, use_container_width=True, hide_index=True)

with tab_lineage:
    st.subheader("Data lineage and control architecture")
    st.caption("This section explains the production-style flow behind the demo so a reviewer can understand that the dashboard is connected to validation outputs, not static mock data.")
    if not lineage.empty:
        st.dataframe(lineage, use_container_width=True, hide_index=True)

    st.subheader("Architecture summary")
    st.markdown(
        """
        1. Synthetic healthcare extracts are generated locally for patients, providers, eligibility, and claims.  
        2. DuckDB acts as the free local warehouse layer, replacing Snowflake for a no-cost demo.  
        3. dbt models and SQL assertions represent transformation and warehouse-level testing.  
        4. Great Expectations and custom business rules validate completeness, accuracy, validity, referential integrity, and clinical coding compliance.  
        5. Governance outputs are written to CSV result tables for steward routing, SLA tracking, scorecards, and audit review.  
        6. Streamlit presents the governance command center in a clean classic theme.
        """
    )

with tab_data:
    st.subheader("Raw synthetic data preview")
    tabs = st.tabs(["Patients", "Providers", "Eligibility", "Claims"])
    for tab, name in zip(tabs, ["patients", "providers", "eligibility", "claims"]):
        with tab:
            path = os.path.join(RAW_DIR, f"{name}.csv")
            if os.path.exists(path):
                st.dataframe(pd.read_csv(path).head(75), use_container_width=True, hide_index=True)
            else:
                st.info(f"{name}.csv is not available. Run validation from the sidebar.")
