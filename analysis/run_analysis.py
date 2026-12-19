"""
Runs sql/cleaning_views.sql then sql/business_questions.sql against the
DuckDB build of OpsPulse, saves each named query's result as CSV, and
renders the key charts as PNGs for the summary report.
"""
import os
import re
import duckdb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

HERE = os.path.dirname(__file__)
SQL_DIR = os.path.join(HERE, "..", "sql")
DB_PATH = os.path.join(HERE, "..", "data", "processed", "opspulse.duckdb")
OUT_DIR = os.path.join(HERE, "..", "data", "processed", "analysis_outputs")
CHART_DIR = os.path.join(OUT_DIR, "charts")
os.makedirs(OUT_DIR, exist_ok=True)
os.makedirs(CHART_DIR, exist_ok=True)

plt.rcParams.update({"figure.facecolor": "white", "axes.facecolor": "white", "font.size": 10})


def parse_named_queries(path):
    text = open(path).read()
    parts = re.split(r"--\s*name:\s*(\w+)", text)
    # parts = [preamble, name1, sql1, name2, sql2, ...]
    queries = {}
    for i in range(1, len(parts), 2):
        name = parts[i].strip()
        sql = parts[i + 1]
        # trim trailing content after the terminating semicolon's statement
        queries[name] = sql.strip().rstrip(";").strip()
    return queries


def main():
    con = duckdb.connect(DB_PATH)
    con.execute(open(os.path.join(SQL_DIR, "cleaning_views.sql")).read())
    queries = parse_named_queries(os.path.join(SQL_DIR, "business_questions.sql"))

    results = {}
    for name, sql in queries.items():
        df = con.execute(sql).fetchdf()
        df.to_csv(os.path.join(OUT_DIR, f"{name}.csv"), index=False)
        results[name] = df
        print(f"  {name:<32s} -> {len(df)} rows")

    # ---- charts ----
    r = results

    # Q1b monthly breach trend
    fig, ax = plt.subplots(figsize=(8, 4))
    d = r["q1_breach_trend_monthly"]
    ax.plot(pd.to_datetime(d["month"]), d["breach_rate_pct"], marker="o", color="#c0392b")
    ax.set_title("SLA Breach Rate by Month")
    ax.set_ylabel("Breach rate (%)")
    ax.set_xlabel("Month")
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(os.path.join(CHART_DIR, "q1_breach_trend_monthly.png"), dpi=130)
    plt.close(fig)

    # Q1c breach by team (top 12)
    fig, ax = plt.subplots(figsize=(8, 5))
    d = r["q1_breach_by_team"].head(12).iloc[::-1]
    ax.barh(d["team_name"], d["breach_rate_pct"], color="#c0392b")
    ax.set_title("SLA Breach Rate by Team (Top 12 Worst)")
    ax.set_xlabel("Breach rate (%)")
    fig.tight_layout()
    fig.savefig(os.path.join(CHART_DIR, "q1_breach_by_team.png"), dpi=130)
    plt.close(fig)

    # Q2 resolution hours by category
    fig, ax = plt.subplots(figsize=(8, 5))
    d = r["q2_resolution_by_category"].sort_values("median_resolution_hours").iloc[::-1]
    ax.barh(d["category_name"], d["median_resolution_hours"], color="#2980b9")
    ax.set_title("Median Resolution Time by Category")
    ax.set_xlabel("Median resolution hours")
    fig.tight_layout()
    fig.savefig(os.path.join(CHART_DIR, "q2_resolution_by_category.png"), dpi=130)
    plt.close(fig)

    # Q3b workload CoV by team (top 12 most unbalanced)
    fig, ax = plt.subplots(figsize=(8, 5))
    d = r["q3_workload_balance_by_team"].head(12).iloc[::-1]
    ax.barh(d["team_name"], d["coeff_of_variation"], color="#8e44ad")
    ax.set_title("Workload Imbalance by Team (Top 12, Coeff. of Variation)")
    ax.set_xlabel("Coefficient of variation (stddev / mean, daily tickets assigned)")
    fig.tight_layout()
    fig.savefig(os.path.join(CHART_DIR, "q3_workload_balance_by_team.png"), dpi=130)
    plt.close(fig)

    # Q4 breach by shift
    fig, ax = plt.subplots(figsize=(6, 4))
    d = r["q4_breach_by_shift"]
    ax.bar(d["shift_name"], d["breach_rate_pct"], color="#d35400")
    ax.set_title("SLA Breach Rate by Assignee Shift")
    ax.set_ylabel("Breach rate (%)")
    plt.xticks(rotation=20, ha="right")
    fig.tight_layout()
    fig.savefig(os.path.join(CHART_DIR, "q4_breach_by_shift.png"), dpi=130)
    plt.close(fig)

    # Q5 reassignment churn vs resolution hours
    fig, ax1 = plt.subplots(figsize=(7, 4.5))
    d = r["q5_reassignment_vs_resolution"]
    ax1.bar(d["assignment_events_bucket"], d["avg_resolution_hours"], color="#16a085", alpha=0.85)
    ax1.set_ylabel("Avg resolution hours", color="#16a085")
    ax2 = ax1.twinx()
    ax2.plot(d["assignment_events_bucket"], d["breach_rate_pct"], color="#c0392b", marker="o")
    ax2.set_ylabel("SLA breach rate (%)", color="#c0392b")
    ax1.set_title("Reassignment Churn vs. Resolution Delay & SLA Breach")
    ax1.set_xlabel("Assignment events per ticket")
    fig.tight_layout()
    fig.savefig(os.path.join(CHART_DIR, "q5_reassignment_vs_resolution.png"), dpi=130)
    plt.close(fig)

    # Q6a CSAT distribution
    fig, ax = plt.subplots(figsize=(6, 4))
    d = r["q6_csat_distribution"]
    ax.bar(d["csat_score"].astype(int).astype(str), d["responses"], color="#27ae60")
    ax.set_title("Customer Satisfaction Score Distribution")
    ax.set_xlabel("CSAT score (1-5)")
    ax.set_ylabel("Responses")
    fig.tight_layout()
    fig.savefig(os.path.join(CHART_DIR, "q6_csat_distribution.png"), dpi=130)
    plt.close(fig)

    # Q6b CSAT vs resolution bucket (collapse reopen/escalation dims for the chart)
    fig, ax = plt.subplots(figsize=(7, 4.5))
    agg = r["q6_csat_vs_factors"].groupby("resolution_bucket").apply(
        lambda g: (g["avg_csat"] * g["tickets"]).sum() / g["tickets"].sum()
    ).reindex(["0-8h", "8-24h", "24-72h", "72h+"])
    ax.bar(agg.index, agg.values, color="#27ae60")
    ax.set_title("Avg CSAT by Resolution Time Bucket")
    ax.set_ylabel("Avg CSAT (1-5)")
    ax.set_ylim(1, 5)
    fig.tight_layout()
    fig.savefig(os.path.join(CHART_DIR, "q6_csat_vs_resolution.png"), dpi=130)
    plt.close(fig)

    # Q7 cost per resolved ticket by department (aggregate teams up)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    d7 = r["q7_cost_efficiency_by_team"]
    dept_agg = d7.groupby("department_name").apply(
        lambda g: g["total_cost_inr"].sum() / g["resolved_tickets"].sum()
    ).sort_values()
    ax.barh(dept_agg.index, dept_agg.values, color="#2c3e50")
    ax.set_title("Cost per Resolved Ticket by Department")
    ax.set_xlabel("INR per resolved ticket")
    fig.tight_layout()
    fig.savefig(os.path.join(CHART_DIR, "q7_cost_per_resolved_by_department.png"), dpi=130)
    plt.close(fig)

    con.close()
    print(f"\nAll query results + charts written under {os.path.abspath(OUT_DIR)}")
    return results


if __name__ == "__main__":
    main()
