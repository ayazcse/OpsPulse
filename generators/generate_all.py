"""
OpsPulse — full generation driver.

    python3 generate_all.py            # full scale (100k+ tickets, 500+ employees, ...)
    python3 generate_all.py --sample   # ~1/15 scale, fast, for validation
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import config as C
import generate_opspulse_data as D
import generate_facts as F

OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "raw")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", action="store_true", help="generate a small sample for quick validation")
    args = ap.parse_args()

    if args.sample:
        C.N_EMPLOYEES = 60
        C.N_CUSTOMERS = 800
        C.N_TICKETS = 6000
        C.N_TEAMS = 10
        print(f"[SAMPLE MODE] scaled-down generation: "
              f"{C.N_TICKETS} tickets, {C.N_EMPLOYEES} employees, {C.N_CUSTOMERS} customers, {C.N_TEAMS} teams")

    t0 = time.time()
    print("\n=== OpsPulse synthetic data generation ===")
    print(f"Seed: {C.SEED}  |  Activity window: {C.DATA_START} -> {C.DATA_END}\n")

    print("[1/4] Dimensions")
    dim_date = D.gen_dim_date()
    D.save(dim_date, "dim_date")

    dim_location = D.gen_dim_location()
    D.save(dim_location, "dim_location")

    dim_shift = D.gen_dim_shift()
    D.save(dim_shift, "dim_shift")

    dim_priority = D.gen_dim_priority()
    D.save(dim_priority, "dim_priority")

    dim_category = D.gen_dim_category()
    D.save(dim_category, "dim_category")

    dim_department = D.gen_dim_department()
    dim_team = D.gen_dim_team(dim_department, dim_location)
    dim_employee_full = D.gen_dim_employee(dim_team)  # includes _load_factor, _is_night helper cols
    dim_team, dim_department = D.backfill_leads(dim_team, dim_department, dim_employee_full)

    D.save(dim_department, "dim_department")
    D.save(dim_team, "dim_team")

    dim_employee_export = dim_employee_full.drop(columns=["_load_factor", "_is_night"])
    D.save(dim_employee_export, "dim_employee")

    dim_customer = D.gen_dim_customer()
    D.save(dim_customer, "dim_customer")

    dim_sla_policy = D.gen_dim_sla_policy(dim_priority, dim_category)
    D.save(dim_sla_policy, "dim_sla_policy")

    print("\n[2/4] Core ticket fact")
    fact_ticket = F.gen_fact_ticket(
        dim_customer, dim_team, dim_department, dim_employee_full,
        dim_category, dim_priority, dim_sla_policy,
    )
    D.save(fact_ticket, "fact_ticket")

    print("\n[3/4] Dependent facts")
    fact_assignment = F.gen_fact_assignment_history(fact_ticket, dim_employee_full, dim_team)
    D.save(fact_assignment, "fact_ticket_assignment_history")

    fact_sla_perf = F.gen_fact_sla_performance(fact_ticket, dim_sla_policy)
    D.save(fact_sla_perf, "fact_sla_performance")

    fact_csat = F.gen_fact_customer_satisfaction(fact_ticket)
    D.save(fact_csat, "fact_customer_satisfaction")

    fact_escalation = F.gen_fact_escalation(fact_ticket, dim_team)
    D.save(fact_escalation, "fact_escalation")

    print("\n[4/4] Workforce facts")
    fact_workload = F.gen_fact_employee_workload(dim_employee_full, dim_shift)
    D.save(fact_workload, "fact_employee_workload")

    fact_cost = F.gen_fact_operational_cost(dim_team, dim_employee_full)
    D.save(fact_cost, "fact_operational_cost")

    elapsed = time.time() - t0
    print(f"\nDone in {elapsed:.1f}s. Files written to: {os.path.abspath(OUT_DIR)}")


if __name__ == "__main__":
    main()
