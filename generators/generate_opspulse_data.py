"""
OpsPulse synthetic data generator.

Generates a full, reproducible synthetic dataset for the OpsPulse project
(fictional company: VaultServe Technologies Pvt. Ltd.). All output is
clearly synthetic and seeded (see config.SEED) for reproducibility.

Usage:
    python3 generate_opspulse_data.py            # full scale
    python3 generate_opspulse_data.py --sample    # ~1/10 scale, for quick testing

Output: CSV files under ../data/raw/, one per table, matching sql/schema.sql.
"""
import argparse
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd
from faker import Faker

sys.path.insert(0, os.path.dirname(__file__))
import config as C

OUT_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "raw")
os.makedirs(OUT_DIR, exist_ok=True)

rng = np.random.default_rng(C.SEED)
fake = Faker("en_IN")
Faker.seed(C.SEED)


def save(df: pd.DataFrame, name: str):
    path = os.path.join(OUT_DIR, f"{name}.csv")
    df.to_csv(path, index=False)
    print(f"  wrote {name:<32s} {len(df):>9,} rows -> {path}")


def date_range_days(start: dt.date, end: dt.date):
    n = (end - start).days + 1
    return [start + dt.timedelta(days=i) for i in range(n)]


# ---------------------------------------------------------------------
# DIMENSIONS
# ---------------------------------------------------------------------

def gen_dim_date():
    days = date_range_days(C.DATE_DIM_START, C.DATE_DIM_END)
    rows = []
    for d in days:
        rows.append(dict(
            date_key=int(d.strftime("%Y%m%d")),
            full_date=d,
            day_of_week=d.isoweekday(),
            day_name=d.strftime("%A"),
            is_weekend=d.isoweekday() in (6, 7),
            week_of_year=d.isocalendar()[1],
            month=d.month,
            month_name=d.strftime("%B"),
            quarter=(d.month - 1) // 3 + 1,
            year=d.year,
            is_indian_holiday=d in C.INDIAN_HOLIDAYS_2025_2026,
        ))
    return pd.DataFrame(rows)


def gen_dim_location():
    rows = []
    for i, (city, state, region) in enumerate(C.LOCATIONS, start=1):
        opened = dt.date(2018, 1, 1) + dt.timedelta(days=int(rng.integers(0, 365 * 4)))
        rows.append(dict(
            location_id=i, city=city, state=state, region=region,
            office_name=f"VaultServe {city} Hub", timezone="Asia/Kolkata",
            opened_date=opened,
        ))
    return pd.DataFrame(rows)


def gen_dim_shift():
    rows = []
    for i, (name, start, end, is_night) in enumerate(C.SHIFTS, start=1):
        rows.append(dict(shift_id=i, shift_name=name, start_time=start,
                          end_time=end, is_night_shift=is_night))
    return pd.DataFrame(rows)


def gen_dim_priority():
    rows = []
    for i, (name, rank, sla) in enumerate(C.PRIORITIES, start=1):
        rows.append(dict(priority_id=i, priority_name=name, priority_rank=rank,
                          default_sla_hours=sla))
    return pd.DataFrame(rows)


def gen_dim_category():
    rows = []
    cid = 1
    for cat, subs, area in C.CATEGORIES:
        for sub in subs:
            rows.append(dict(category_id=cid, category_name=cat,
                              subcategory_name=sub, product_area=area))
            cid += 1
    return pd.DataFrame(rows)


def gen_dim_department():
    rows = []
    for i, name in enumerate(C.DEPARTMENTS, start=1):
        rows.append(dict(department_id=i, department_name=name,
                          department_head_employee_id=None))
    return pd.DataFrame(rows)


def gen_dim_team(dim_department, dim_location):
    n = C.N_TEAMS
    dept_ids = dim_department.department_id.tolist()
    loc_ids = dim_location.location_id.tolist()
    rows = []
    for i in range(1, n + 1):
        dept_id = int(rng.choice(dept_ids))
        loc_id = int(rng.choice(loc_ids))
        team_type = str(rng.choice(C.TEAM_TYPES))
        created = C.DATA_START - dt.timedelta(days=int(rng.integers(30, 900)))
        rows.append(dict(
            team_id=i,
            team_name=f"{team_type} Team {i:02d}",
            department_id=dept_id,
            location_id=loc_id,
            team_lead_employee_id=None,
            team_type=team_type,
            created_date=created,
        ))
    return pd.DataFrame(rows)


def gen_dim_employee(dim_team):
    n = C.N_EMPLOYEES
    team_ids = dim_team.team_id.tolist()
    # assign employees to teams unevenly on purpose (feeds workload imbalance)
    team_weights = rng.dirichlet(np.full(len(team_ids), 2.0))
    emp_team = rng.choice(team_ids, size=n, p=team_weights)

    rows = []
    for i in range(1, n + 1):
        team_id = int(emp_team[i - 1])
        team_row = dim_team.loc[dim_team.team_id == team_id].iloc[0]
        dept_id = int(team_row.department_id)
        loc_id = int(team_row.location_id)
        designation = str(rng.choice(C.DESIGNATIONS, p=C.DESIGNATION_WEIGHTS))
        gender = str(rng.choice(["Male", "Female"], p=[0.62, 0.38]))
        shift_id = int(rng.integers(1, len(C.SHIFTS) + 1))
        is_night = bool(C.SHIFTS[shift_id - 1][3])
        # workload imbalance bucket: ~15% overloaded, ~15% underloaded, rest normal
        bucket = rng.choice(["over", "under", "normal"], p=[0.15, 0.15, 0.70])
        load_factor = {
            "over": rng.uniform(1.4, 2.2),
            "under": rng.uniform(0.3, 0.6),
            "normal": rng.uniform(0.8, 1.2),
        }[bucket]
        dob = fake.date_of_birth(minimum_age=22, maximum_age=45)
        hire_earliest = max(dt.date(2017, 1, 1), team_row.created_date)
        hire_span_days = max((C.DATA_END - hire_earliest).days, 30)
        hire_date = hire_earliest + dt.timedelta(days=int(rng.integers(0, hire_span_days)))
        is_active = bool(rng.random() > 0.08)  # ~8% attrited
        exit_date = None
        if not is_active:
            exit_span = max((C.DATA_END - hire_date).days, 1)
            exit_date = hire_date + dt.timedelta(days=int(rng.integers(30, exit_span + 30)))
            if exit_date > C.DATA_END:
                exit_date = C.DATA_END
        base_cost = {
            "Associate": rng.normal(32000, 4000),
            "Senior Associate": rng.normal(45000, 5000),
            "Team Lead": rng.normal(62000, 6000),
            "Manager": rng.normal(95000, 10000),
        }[designation]
        rows.append(dict(
            employee_id=i,
            employee_code=f"VS-EMP-{i:05d}",
            full_name=fake.name_male() if gender == "Male" else fake.name_female(),
            gender=gender,
            date_of_birth=dob,
            hire_date=hire_date,
            exit_date=exit_date,
            is_active=is_active,
            designation=designation,
            department_id=dept_id,
            team_id=team_id,
            location_id=loc_id,
            manager_employee_id=None,  # filled below
            shift_id=shift_id,
            base_monthly_cost_inr=round(max(base_cost, 18000), 2),
            _load_factor=round(float(load_factor), 3),
            _is_night=is_night,
        ))
    df = pd.DataFrame(rows)

    # Assign managers: Team Leads report to a Manager in same department;
    # Associates/Senior Associates report to a Team Lead (or Manager) in
    # their own team if one exists, else same department.
    managers_by_dept = {d: g.employee_id.tolist() for d, g in
                         df[df.designation == "Manager"].groupby("department_id")}
    leads_by_team = {t: g.employee_id.tolist() for t, g in
                      df[df.designation == "Team Lead"].groupby("team_id")}
    leads_by_dept = {d: g.employee_id.tolist() for d, g in
                      df[df.designation == "Team Lead"].groupby("department_id")}

    manager_col = []
    for _, r in df.iterrows():
        if r.designation == "Manager":
            manager_col.append(None)
        elif r.designation == "Team Lead":
            cands = managers_by_dept.get(r.department_id)
            manager_col.append(int(rng.choice(cands)) if cands else None)
        else:
            cands = leads_by_team.get(r.team_id) or leads_by_dept.get(r.department_id) \
                    or managers_by_dept.get(r.department_id)
            manager_col.append(int(rng.choice(cands)) if cands else None)
    df["manager_employee_id"] = manager_col
    return df


def backfill_leads(dim_team, dim_department, dim_employee):
    # team_lead = a Team Lead/Manager in that team if present
    team_lead = {}
    for t in dim_team.team_id:
        cands = dim_employee[(dim_employee.team_id == t) &
                              (dim_employee.designation.isin(["Team Lead", "Manager"]))]
        if len(cands):
            team_lead[t] = int(cands.sample(1, random_state=int(rng.integers(0, 1_000_000))).employee_id.iloc[0])
    dim_team["team_lead_employee_id"] = dim_team.team_id.map(team_lead)

    dept_head = {}
    for d in dim_department.department_id:
        cands = dim_employee[(dim_employee.department_id == d) &
                              (dim_employee.designation == "Manager")]
        if len(cands):
            dept_head[d] = int(cands.sample(1, random_state=int(rng.integers(0, 1_000_000))).employee_id.iloc[0])
    dim_department["department_head_employee_id"] = dim_department.department_id.map(dept_head)
    return dim_team, dim_department


def gen_dim_customer():
    n = C.N_CUSTOMERS
    rows = []
    for i in range(1, n + 1):
        onboarded = dt.date(2017, 6, 1) + dt.timedelta(days=int(rng.integers(0, (C.DATA_END - dt.date(2017, 6, 1)).days)))
        rows.append(dict(
            customer_id=i,
            customer_code=f"CUST-{i:06d}",
            account_name=fake.company(),
            industry=str(rng.choice(C.INDUSTRIES)),
            customer_tier=str(rng.choice(C.CUSTOMER_TIERS, p=C.CUSTOMER_TIER_WEIGHTS)),
            region=str(rng.choice([r for _, _, r in C.LOCATIONS])),
            onboarded_date=onboarded,
            is_active=bool(rng.random() > 0.05),
        ))
    return pd.DataFrame(rows)


def gen_dim_sla_policy(dim_priority, dim_category):
    rows = []
    sid = 1
    cat_multiplier = {row.category_id: float(rng.uniform(0.85, 1.35))
                       for _, row in dim_category.iterrows()}
    for _, p in dim_priority.iterrows():
        for _, c in dim_category.iterrows():
            mult = cat_multiplier[c.category_id]
            rows.append(dict(
                sla_policy_id=sid,
                priority_id=int(p.priority_id),
                category_id=int(c.category_id),
                response_sla_hours=round(float(p.default_sla_hours) * 0.35 * mult, 2),
                resolution_sla_hours=round(float(p.default_sla_hours) * mult, 2),
                effective_from=C.DATA_START - dt.timedelta(days=60),
                effective_to=None,
            ))
            sid += 1
    return pd.DataFrame(rows)


if __name__ == "__main__":
    print("This module is imported by generate_all.py — run that instead.")
