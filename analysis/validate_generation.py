"""Quick validation pass over the generated raw CSVs: row counts, referential
sanity, and confirmation that the intended data-quality issues are present
at roughly the designed rates."""
import os
import pandas as pd

RAW = os.path.join(os.path.dirname(__file__), "..", "data", "raw")


def load(name):
    return pd.read_csv(os.path.join(RAW, f"{name}.csv"))


def main():
    ticket = load("fact_ticket")
    emp = load("dim_employee")
    assign = load("fact_ticket_assignment_history")
    sla = load("fact_sla_performance")
    csat = load("fact_customer_satisfaction")
    esc = load("fact_escalation")
    workload = load("fact_employee_workload")
    cost = load("fact_operational_cost")
    customer = load("dim_customer")
    team = load("dim_team")

    print("=== SCALE TARGETS ===")
    print(f"tickets            : {len(ticket):>8,}  (target 100,000+)   {'OK' if len(ticket) >= 100000 else 'FAIL'}")
    print(f"employees           : {len(emp):>8,}  (target 500+)        {'OK' if len(emp) >= 500 else 'FAIL'}")
    print(f"teams               : {len(team):>8,}  (target 30+)         {'OK' if len(team) >= 30 else 'FAIL'}")
    print(f"customers           : {len(customer):>8,}  (target 10,000+)     {'OK' if len(customer) >= 10000 else 'FAIL'}")
    span_days = (pd.to_datetime(ticket.created_ts).max() - pd.to_datetime(ticket.created_ts).min()).days
    print(f"ticket activity span: {span_days} days (~{span_days/365:.2f} yrs) (target 2+ yrs) "
          f"{'OK' if span_days >= 365*2*0.95 else 'FAIL'}")

    print("\n=== DATA QUALITY ISSUES (designed rates) ===")
    n = len(ticket)
    miss_resp = ticket.first_response_ts.isna().mean()
    print(f"missing first_response_ts      : {miss_resp:.2%}  (target ~4%)")
    dup_numbers = n - ticket.ticket_number.nunique()
    print(f"duplicate ticket_number rows    : {dup_numbers:,} ({dup_numbers/n:.2%})  (target ~0.6%)")
    miss_sla = ticket.sla_policy_id.isna().mean()
    print(f"missing sla_policy_id           : {miss_sla:.2%}  (target ~1%)")
    orphan_rate = (assign.assigned_employee_id > emp.employee_id.max()).mean()
    print(f"orphaned assignment employee_id : {orphan_rate:.2%}  (target ~1.5%)")
    neg_dur = (pd.to_datetime(ticket.resolved_ts) <= pd.to_datetime(ticket.created_ts)).sum()
    print(f"non-positive resolution duration: {neg_dur:,} ({neg_dur/n:.2%})  (target ~0.3%+injected)")
    closed_no_resolved = ((ticket.status == "Closed") & ticket.resolved_ts.isna()).sum()
    open_with_resolved = ((ticket.status == "Open") & ticket.resolved_ts.notna()).sum()
    print(f"invalid status/ts combos        : {closed_no_resolved + open_with_resolved:,} "
          f"({(closed_no_resolved+open_with_resolved)/n:.2%})  (target ~0.8%)")

    print("\n=== BUSINESS SANITY CHECKS ===")
    print(f"overall status distribution:\n{ticket.status.value_counts(normalize=True).round(3)}")
    resolved = ticket[ticket.sla_breached.notna()]
    print(f"\noverall SLA breach rate (of evaluated tickets): {resolved.sla_breached.astype(bool).mean():.2%}")
    print(f"escalation rate: {ticket.is_escalated.astype(bool).mean():.2%}  "
          f"(fact_escalation rows: {len(esc):,}, should be >= escalated ticket count {ticket.is_escalated.sum():,})")
    print(f"CSAT avg score (responded only): {csat.csat_score.dropna().mean():.2f} / 5, "
          f"response rate: {csat.csat_score.notna().mean():.2%}")

    print("\nworkload imbalance check — tickets assigned per employee per day, by employee (top 5 vs bottom 5 mean):")
    per_emp = workload.groupby("employee_id").tickets_assigned_during_day.mean().sort_values()
    print(f"  bottom 5 mean daily assigned: {per_emp.head(5).mean():.2f}")
    print(f"  top 5 mean daily assigned   : {per_emp.tail(5).mean():.2f}")

    print(f"\ntotal operational cost (all teams, all months): INR {cost.total_cost_inr.sum():,.0f}")

    print("\n=== REFERENTIAL INTEGRITY SPOT CHECKS ===")
    bad_cust = (~ticket.customer_id.isin(customer.customer_id)).sum()
    bad_team = (~ticket.current_team_id.isin(team.team_id)).sum()
    print(f"tickets with invalid customer_id: {bad_cust}  (expect 0)")
    print(f"tickets with invalid team_id    : {bad_team}  (expect 0)")
    print(f"sla_performance rows per ticket (avg, among tickets with a policy): "
          f"{len(sla) / ticket.sla_policy_id.notna().sum():.2f} (expect ~2.0)")

    print("\nValidation complete.")


if __name__ == "__main__":
    main()
