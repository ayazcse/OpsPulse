"""
OpsPulse synthetic data generator — fact tables (depends on dimensions).
"""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
import config as C

rng = np.random.default_rng(C.SEED + 1)

DEPT_BY_CATEGORY = {
    "Login & Access": "Technical Support",
    "Billing": "Billing & Accounts",
    "Network & Connectivity": "Platform Operations",
    "Application Bug": "Technical Support",
    "Data & Reporting": "Platform Operations",
    "Onboarding": "Customer Onboarding",
    "Security": "Platform Operations",
    "Hardware/Device": "Technical Support",
    "Service Request": "Platform Operations",
    "General Inquiry": "Technical Support",
}

CATEGORY_WEIGHT = {
    "Login & Access": 1.6, "Billing": 1.3, "Network & Connectivity": 1.0,
    "Application Bug": 1.7, "Data & Reporting": 0.9, "Onboarding": 0.7,
    "Security": 0.5, "Hardware/Device": 0.6, "Service Request": 0.8,
    "General Inquiry": 1.1,
}


def _day_weights(days):
    """Weekday > weekend, mild upward trend toward recent dates."""
    n = len(days)
    w = np.ones(n)
    for i, d in enumerate(days):
        if d.isoweekday() in (6, 7):
            w[i] *= 0.45
        # mild growth trend: later days weighted up a bit
        frac = i / max(n - 1, 1)
        w[i] *= (0.75 + 0.5 * frac)
    return w / w.sum()


def _time_of_day_seconds(n):
    """Business-hours-weighted random second-of-day offsets."""
    hours = rng.choice(
        np.arange(24),
        size=n,
        p=_hour_weights(),
    )
    minutes = rng.integers(0, 60, size=n)
    seconds = rng.integers(0, 60, size=n)
    return hours * 3600 + minutes * 60 + seconds


def _hour_weights():
    base = np.array([
        0.015, 0.01, 0.008, 0.007, 0.008, 0.012,  # 0-5
        0.02, 0.035, 0.055, 0.07, 0.075, 0.07,    # 6-11
        0.065, 0.07, 0.075, 0.07, 0.065, 0.055,   # 12-17
        0.045, 0.035, 0.028, 0.022, 0.018, 0.016,  # 18-23
    ])
    return base / base.sum()


def gen_fact_ticket(dim_customer, dim_team, dim_department, dim_employee,
                     dim_category, dim_priority, dim_sla_policy):
    n = C.N_TICKETS
    print(f"  generating fact_ticket ({n:,} rows) ...")

    days = pd.date_range(C.DATA_START, C.DATA_END, freq="D").date
    day_w = _day_weights(list(days))
    day_idx = rng.choice(len(days), size=n, p=day_w)
    created_dates = np.array(days)[day_idx]
    sec_offsets = _time_of_day_seconds(n)
    created_ts = [
        dt.datetime.combine(d, dt.time()) + dt.timedelta(seconds=int(s))
        for d, s in zip(created_dates, sec_offsets)
    ]

    # category (weighted)
    cat_names = dim_category.category_name.tolist()
    cat_ids = dim_category.category_id.tolist()
    cat_w = np.array([CATEGORY_WEIGHT[dim_category.loc[dim_category.category_id == cid, "category_name"].iloc[0]]
                       for cid in cat_ids], dtype=float)
    cat_w = cat_w / cat_w.sum()
    category_id = rng.choice(cat_ids, size=n, p=cat_w)
    category_name_arr = dim_category.set_index("category_id").category_name.reindex(category_id).values

    # priority (weighted: P1 rare)
    priority_id = rng.choice(dim_priority.priority_id.tolist(), size=n, p=[0.05, 0.20, 0.50, 0.25])

    # customer (tier-weighted ticket volume)
    tier_mult = {"Platinum": 3.2, "Gold": 2.0, "Silver": 1.0, "Bronze": 0.55}
    cust_w = dim_customer.customer_tier.map(tier_mult).values.astype(float)
    cust_w = cust_w / cust_w.sum()
    customer_id = rng.choice(dim_customer.customer_id.values, size=n, p=cust_w)

    # department -> team -> location, derived from category
    dept_name_for_cat = np.vectorize(DEPT_BY_CATEGORY.get)(category_name_arr)
    dept_lookup = dim_department.set_index("department_name").department_id.to_dict()
    dept_id_for_row = np.vectorize(dept_lookup.get)(dept_name_for_cat)

    teams_by_dept = {d: g.team_id.values for d, g in dim_team.groupby("department_id")}
    team_loc = dim_team.set_index("team_id").location_id.to_dict()
    current_team_id = np.empty(n, dtype=int)
    for d, idxs in pd.Series(dept_id_for_row).groupby(dept_id_for_row).groups.items():
        pool = teams_by_dept.get(d)
        if pool is None or len(pool) == 0:
            pool = dim_team.team_id.values
        current_team_id[list(idxs)] = rng.choice(pool, size=len(idxs))
    location_id = np.vectorize(team_loc.get)(current_team_id)

    # assignee: active employee within the assigned team (fallback: any active employee)
    emp_by_team = {t: g.employee_id.values for t, g in
                   dim_employee[dim_employee.is_active].groupby("team_id")}
    all_active = dim_employee[dim_employee.is_active].employee_id.values
    current_assignee = np.empty(n, dtype=object)
    for t in np.unique(current_team_id):
        mask = current_team_id == t
        pool = emp_by_team.get(int(t))
        if pool is None or len(pool) == 0:
            pool = all_active
        current_assignee[mask] = rng.choice(pool, size=mask.sum())
    current_assignee = current_assignee.astype(int)

    # sla policy lookup by (priority, category)
    sla_lookup = dim_sla_policy.set_index(["priority_id", "category_id"])
    keys = list(zip(priority_id.tolist(), category_id.tolist()))
    sla_policy_id = np.array([sla_lookup.loc[k, "sla_policy_id"] for k in keys])
    response_sla_h = np.array([sla_lookup.loc[k, "response_sla_hours"] for k in keys], dtype=float)
    resolution_sla_h = np.array([sla_lookup.loc[k, "resolution_sla_hours"] for k in keys], dtype=float)

    # employee load factor -> breach propensity (reuse employee gen draw deterministically)
    load_factor = dim_employee.set_index("employee_id")["_load_factor"].reindex(current_assignee).values
    shift_night = dim_employee.set_index("employee_id")["_is_night"].reindex(current_assignee).values.astype(bool)

    priority_breach_base = {1: 0.22, 2: 0.19, 3: 0.15, 4: 0.10}
    base_breach = np.vectorize(priority_breach_base.get)(priority_id)
    breach_prob = np.clip(base_breach * (0.6 + 0.5 * load_factor) * np.where(shift_night, 1.25, 1.0), 0.03, 0.65)
    is_breached_resolution = rng.random(n) < breach_prob
    is_breached_response = rng.random(n) < (breach_prob * 0.8)

    resp_factor = np.where(is_breached_response, rng.uniform(1.05, 2.2, n), rng.uniform(0.2, 0.98, n))
    res_factor = np.where(is_breached_resolution, rng.uniform(1.05, 2.8, n), rng.uniform(0.15, 0.98, n))

    first_response_ts = [c + dt.timedelta(hours=float(h) * f) for c, h, f in zip(created_ts, response_sla_h, resp_factor)]
    resolution_hours_actual = resolution_sla_h * res_factor

    now = dt.datetime.combine(C.DATA_END, dt.time(18, 0))
    age_hours = np.array([(now - c).total_seconds() / 3600 for c in created_ts])

    # whether ticket has reached resolution yet, given its actual resolution duration
    is_resolved_by_now = age_hours > resolution_hours_actual
    # very recent tickets: force a chunk to be genuinely still open regardless
    recent_open_force = (age_hours < 72) & (rng.random(n) < 0.55)
    is_resolved_by_now = is_resolved_by_now & ~recent_open_force

    resolved_ts = [
        (c + dt.timedelta(hours=float(h))) if r else None
        for c, h, r in zip(created_ts, resolution_hours_actual, is_resolved_by_now)
    ]
    closed_ts = [
        (r + dt.timedelta(hours=float(rng.uniform(1, 48)))) if r is not None and rng.random() < 0.88 else None
        for r in resolved_ts
    ]

    status = []
    for r_ts, c_ts, esc_roll in zip(resolved_ts, closed_ts, rng.random(n)):
        if r_ts is None:
            status.append(str(rng.choice(["Open", "In Progress", "Pending Customer", "Escalated"],
                                          p=[0.30, 0.40, 0.20, 0.10])))
        elif c_ts is not None:
            status.append("Closed")
        else:
            status.append("Resolved")
    status = np.array(status)

    reopen_count = rng.choice([0, 1, 2, 3], size=n, p=[0.84, 0.11, 0.04, 0.01])
    reopen_count = np.where(status == "Open", 0, reopen_count)  # tickets never resolved can't be "reopened" yet
    status = np.where((reopen_count > 0) & (status == "Resolved") & (rng.random(n) < 0.35), "Reopened", status)

    resolved_hours_for_corr = np.where(is_resolved_by_now, resolution_hours_actual, np.nan)
    esc_prob = np.clip(0.06 + np.where(priority_id <= 2, 0.07, 0.0) +
                        np.where(np.nan_to_num(resolved_hours_for_corr, nan=0) > resolution_sla_h * 1.3, 0.08, 0.0) +
                        np.where(reopen_count > 0, 0.06, 0.0), 0.02, 0.5)
    is_escalated = rng.random(n) < esc_prob

    sla_breached = np.where(is_resolved_by_now, is_breached_resolution, None)

    channel = rng.choice(C.CHANNELS, size=n, p=[0.30, 0.22, 0.33, 0.15])
    source_system = rng.choice(C.SOURCE_SYSTEMS, size=n, p=[0.35, 0.3, 0.25, 0.10])

    years = np.array([d.year for d in created_dates])
    seq_per_year = {}
    ticket_number = []
    for y in years:
        seq_per_year.setdefault(y, 0)
        seq_per_year[y] += 1
        ticket_number.append(f"TCK-{y}-{seq_per_year[y]:07d}")

    df = pd.DataFrame({
        "ticket_id": np.arange(1, n + 1),
        "ticket_number": ticket_number,
        "customer_id": customer_id,
        "category_id": category_id,
        "priority_id": priority_id,
        "current_team_id": current_team_id,
        "current_assignee_employee_id": current_assignee,
        "location_id": location_id,
        "sla_policy_id": sla_policy_id,
        "created_date_key": [int(d.strftime("%Y%m%d")) for d in created_dates],
        "created_ts": created_ts,
        "first_response_ts": first_response_ts,
        "resolved_ts": resolved_ts,
        "closed_ts": closed_ts,
        "status": status,
        "reopen_count": reopen_count,
        "is_escalated": is_escalated,
        "sla_breached": sla_breached,
        "channel": channel,
        "source_system": source_system,
    })

    # ---- inject data quality issues (documented in schema/data_dictionary.md) ----
    idx = df.index.values

    # 1) missing first_response_ts (~4%)
    miss_resp = rng.choice(idx, size=int(0.04 * n), replace=False)
    df.loc[miss_resp, "first_response_ts"] = None

    # 2) duplicate ticket_number (~0.6%) — reuse another row's number
    dup_rows = rng.choice(idx, size=int(0.006 * n), replace=False)
    donor_rows = rng.choice(idx, size=len(dup_rows), replace=True)
    df.loc[dup_rows, "ticket_number"] = df.loc[donor_rows, "ticket_number"].values

    # 3) missing sla_policy_id (~1%)
    miss_sla = rng.choice(idx, size=int(0.01 * n), replace=False)
    df.loc[miss_sla, "sla_policy_id"] = None

    # 4) invalid status / timestamp combinations (~0.8%)
    bad_status = rng.choice(idx, size=int(0.008 * n), replace=False)
    half = len(bad_status) // 2
    df.loc[bad_status[:half], "status"] = "Closed"
    df.loc[bad_status[:half], "resolved_ts"] = None  # Closed but never resolved
    df.loc[bad_status[half:], "status"] = "Open"
    # Open but has a resolved_ts (contradiction) — only where one exists, else borrow one
    fallback_res_ts = df.loc[df.resolved_ts.notna(), "resolved_ts"].sample(
        n=len(bad_status) - half, replace=True, random_state=int(rng.integers(0, 1_000_000))).values
    df.loc[bad_status[half:], "resolved_ts"] = fallback_res_ts

    # 5) negative/zero resolution duration (~0.3%) — resolved_ts <= created_ts
    bad_dur = rng.choice(df[df.resolved_ts.notna()].index.values,
                          size=min(int(0.003 * n), df.resolved_ts.notna().sum()), replace=False)
    df.loc[bad_dur, "resolved_ts"] = df.loc[bad_dur, "created_ts"] - pd.to_timedelta(
        rng.integers(1, 600, size=len(bad_dur)), unit="m")

    return df


def gen_fact_assignment_history(fact_ticket, dim_employee, dim_team):
    print("  generating fact_ticket_assignment_history ...")
    n_tickets = len(fact_ticket)
    reassigned_mask = rng.random(n_tickets) < 0.25
    n_events = np.where(reassigned_mask, rng.integers(2, 5, n_tickets), 1)

    emp_active_ids = dim_employee[dim_employee.is_active].employee_id.values
    rows = []
    hist_id = 1
    for i, (tid, created, team0, assignee0, n_ev) in enumerate(zip(
            fact_ticket.ticket_id, fact_ticket.created_ts,
            fact_ticket.current_team_id, fact_ticket.current_assignee_employee_id,
            n_events)):
        t = created
        team = team0
        for seq in range(1, int(n_ev) + 1):
            reason = "Initial" if seq == 1 else str(rng.choice(
                ["Load Balancing", "Escalation", "Skill Mismatch", "Shift Handover", "Incorrect Routing"]))
            emp = assignee0 if seq == n_ev else int(rng.choice(emp_active_ids))
            assigned_ts = t
            unassigned_ts = assigned_ts + dt.timedelta(hours=float(rng.uniform(2, 96))) if seq < n_ev else None
            rows.append((hist_id, tid, seq, emp, team, assigned_ts, unassigned_ts, reason))
            hist_id += 1
            if unassigned_ts is not None:
                t = unassigned_ts
                team = int(rng.choice(dim_team.team_id.values))

    df = pd.DataFrame(rows, columns=[
        "assignment_history_id", "ticket_id", "sequence_no", "assigned_employee_id",
        "assigned_team_id", "assigned_ts", "unassigned_ts", "reassignment_reason",
    ])

    # inject orphaned employee references (~1.5%) — ids beyond the real employee range
    idx = df.index.values
    orphan = rng.choice(idx, size=int(0.015 * len(df)), replace=False)
    max_emp = dim_employee.employee_id.max()
    df.loc[orphan, "assigned_employee_id"] = max_emp + rng.integers(1, 500, size=len(orphan))
    return df


def gen_fact_sla_performance(fact_ticket, dim_sla_policy):
    print("  generating fact_sla_performance ...")
    merged = fact_ticket.merge(
        dim_sla_policy[["sla_policy_id", "response_sla_hours", "resolution_sla_hours"]],
        on="sla_policy_id", how="left")

    rows = []
    perf_id = 1
    for _, r in merged.iterrows():
        if pd.isna(r.sla_policy_id):
            continue
        target_resp = r.created_ts + dt.timedelta(hours=float(r.response_sla_hours))
        actual_resp = r.first_response_ts
        breached_resp = (pd.notna(actual_resp) and actual_resp > target_resp)
        breach_min_resp = int((actual_resp - target_resp).total_seconds() / 60) if pd.notna(actual_resp) else None
        rows.append((perf_id, r.ticket_id, int(r.sla_policy_id), "Response",
                      target_resp, actual_resp, bool(breached_resp), breach_min_resp))
        perf_id += 1

        target_res = r.created_ts + dt.timedelta(hours=float(r.resolution_sla_hours))
        actual_res = r.resolved_ts
        breached_res = (pd.notna(actual_res) and actual_res > target_res)
        breach_min_res = int((actual_res - target_res).total_seconds() / 60) if pd.notna(actual_res) else None
        rows.append((perf_id, r.ticket_id, int(r.sla_policy_id), "Resolution",
                      target_res, actual_res, bool(breached_res), breach_min_res))
        perf_id += 1

    return pd.DataFrame(rows, columns=[
        "sla_perf_id", "ticket_id", "sla_policy_id", "checkpoint_type",
        "target_ts", "actual_ts", "is_breached", "breach_minutes",
    ])


def _shift_hours(start, end):
    s = start.hour * 60 + start.minute
    e = end.hour * 60 + end.minute
    if e <= s:
        e += 24 * 60
    return (e - s) / 60.0


def gen_fact_employee_workload(dim_employee, dim_shift):
    print("  generating fact_employee_workload ...")
    shift_hours = {row.shift_id: _shift_hours(row.start_time, row.end_time)
                   for _, row in dim_shift.iterrows()}

    all_rows = []
    wl_id = 1
    for _, emp in dim_employee.iterrows():
        start = max(emp.hire_date, C.DATA_START)
        end = min(emp.exit_date if pd.notna(emp.exit_date) else C.DATA_END, C.DATA_END)
        if start > end:
            continue
        days = pd.date_range(start, end, freq="D")
        n = len(days)
        is_weekend = np.array([d.isoweekday() in (6, 7) for d in days])
        is_leave = rng.random(n) < 0.035
        weekend_factor = np.where(is_weekend, 0.35, 1.0)

        base_daily = {"Associate": 5.5, "Senior Associate": 6.2,
                      "Team Lead": 4.0, "Manager": 2.0}[emp.designation]
        lam = np.clip(base_daily * emp._load_factor * weekend_factor, 0.05, None)
        assigned = rng.poisson(lam)
        assigned = np.where(is_leave, 0, assigned)
        # resolution roughly tracks assignment with a day or two of lag noise
        resolved = np.clip(rng.poisson(lam * rng.uniform(0.85, 1.05, n)), 0, None)
        resolved = np.where(is_leave, 0, resolved)

        hrs = shift_hours[int(emp.shift_id)]
        hours_logged = np.where(is_leave, 0.0, np.round(hrs * rng.uniform(0.85, 1.03, n), 2))

        open_start = np.zeros(n, dtype=int)
        open_end = np.zeros(n, dtype=int)
        running = 0
        for i in range(n):
            open_start[i] = running
            running = max(running + int(assigned[i]) - int(resolved[i]), 0)
            open_end[i] = running

        for i, d in enumerate(days):
            all_rows.append((
                wl_id, int(emp.employee_id), int(d.strftime("%Y%m%d")),
                int(open_start[i]), int(assigned[i]), int(resolved[i]), int(open_end[i]),
                float(hours_logged[i]), bool(is_leave[i]), int(emp.shift_id),
            ))
            wl_id += 1

    return pd.DataFrame(all_rows, columns=[
        "workload_id", "employee_id", "date_key", "tickets_open_start_of_day",
        "tickets_assigned_during_day", "tickets_resolved_during_day",
        "tickets_open_end_of_day", "hours_logged", "is_on_leave", "shift_id",
    ])


def gen_fact_customer_satisfaction(fact_ticket):
    print("  generating fact_customer_satisfaction ...")
    resolved = fact_ticket[fact_ticket.status.isin(["Resolved", "Closed", "Reopened"])].copy()
    surveyed = resolved.sample(frac=0.40, random_state=int(rng.integers(0, 1_000_000)))

    n = len(surveyed)
    survey_sent_ts = surveyed.resolved_ts.fillna(surveyed.created_ts) + pd.to_timedelta(
        rng.integers(1, 6, n), unit="h")

    responded_mask = rng.random(n) < 0.65
    response_delay_h = rng.uniform(1, 96, n)
    survey_response_ts = np.where(
        responded_mask,
        survey_sent_ts + pd.to_timedelta(response_delay_h, unit="h"),
        np.datetime64("NaT"),
    )

    res_hours = (surveyed.resolved_ts - surveyed.created_ts).dt.total_seconds() / 3600
    res_hours = res_hours.fillna(res_hours.median())
    base_score = rng.normal(4.3, 0.6, n)
    penalty = np.clip(res_hours / 48.0, 0, 1.5) * 0.6 + surveyed.reopen_count.values * 0.4 \
        + surveyed.sla_breached.fillna(False).astype(bool).values * 0.5
    score = np.clip(np.round(base_score - penalty), 1, 5)
    score = np.where(responded_mask, score, np.nan)

    df = pd.DataFrame({
        "csat_id": np.arange(1, n + 1),
        "ticket_id": surveyed.ticket_id.values,
        "customer_id": surveyed.customer_id.values,
        "survey_sent_ts": survey_sent_ts.values,
        "survey_response_ts": survey_response_ts,
        "csat_score": score,
        "nps_comment_flag": (responded_mask & (rng.random(n) < 0.3)),
    })
    return df


def gen_fact_escalation(fact_ticket, dim_team):
    print("  generating fact_escalation ...")
    esc_tickets = fact_ticket[fact_ticket.is_escalated].copy()
    n_events = np.where(rng.random(len(esc_tickets)) < 0.10, 2, 1)

    esc_teams = dim_team[dim_team.team_type == "Escalations"]
    rows = []
    eid = 1
    for (_, t), n_ev in zip(esc_tickets.iterrows(), n_events):
        end_bound = t.resolved_ts if pd.notna(t.resolved_ts) else dt.datetime.combine(C.DATA_END, dt.time(18, 0))
        span_h = max((end_bound - t.created_ts).total_seconds() / 3600, 1)
        for k in range(int(n_ev)):
            esc_ts = t.created_ts + dt.timedelta(hours=float(rng.uniform(0.2, span_h)))
            to_team_pool = esc_teams[esc_teams.department_id == t.current_team_id] \
                if False else esc_teams  # escalate to any escalations team (dept match not guaranteed)
            to_team = int(rng.choice(to_team_pool.team_id.values)) if len(to_team_pool) else int(
                rng.choice(dim_team.team_id.values))
            reason = str(rng.choice(C.ESCALATION_REASONS))
            resolved_esc = None
            if pd.notna(t.resolved_ts) and rng.random() < 0.85:
                resolved_esc = esc_ts + dt.timedelta(hours=float(rng.uniform(0.5, 48)))
                if resolved_esc > t.resolved_ts:
                    resolved_esc = t.resolved_ts
            rows.append((eid, t.ticket_id, int(t.current_team_id), to_team, esc_ts, reason, resolved_esc))
            eid += 1

    return pd.DataFrame(rows, columns=[
        "escalation_id", "ticket_id", "escalated_from_team_id", "escalated_to_team_id",
        "escalated_ts", "escalation_reason", "resolved_ts",
    ])


def gen_fact_operational_cost(dim_team, dim_employee):
    print("  generating fact_operational_cost ...")
    months = pd.period_range(C.DATA_START, C.DATA_END, freq="M")
    rows = []
    cid = 1
    emp_cost = dim_employee.set_index("employee_id")
    for _, team in dim_team.iterrows():
        team_emps = dim_employee[dim_employee.team_id == team.team_id]
        if team_emps.empty:
            continue
        avg_load = team_emps._load_factor.mean()
        for m in months:
            m_start = m.start_time.date()
            m_end = m.end_time.date()
            active = team_emps[
                (team_emps.hire_date <= m_end) &
                (team_emps.exit_date.isna() | (team_emps.exit_date >= m_start))
            ]
            headcount = len(active)
            if headcount == 0:
                continue
            labor = active.base_monthly_cost_inr.sum() * float(rng.uniform(0.97, 1.05))
            overtime = labor * np.clip(0.03 + (avg_load - 1.0) * 0.08, 0.0, 0.35) * float(rng.uniform(0.8, 1.2))
            tooling = headcount * 4500 * float(rng.uniform(0.9, 1.1))
            total = labor + overtime + tooling
            rows.append((cid, int(team.team_id), int(f"{m.year}{m.month:02d}"),
                         round(float(headcount), 2), round(labor, 2), round(overtime, 2),
                         round(tooling, 2), round(total, 2)))
            cid += 1
    return pd.DataFrame(rows, columns=[
        "cost_id", "team_id", "month_key", "headcount_avg", "total_labor_cost_inr",
        "overtime_cost_inr", "tooling_cost_inr", "total_cost_inr",
    ])
