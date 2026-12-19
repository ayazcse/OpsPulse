# OpsPulse — Data Dictionary & Schema Design

Star schema: conformed dimensions + 7 fact tables. All surrogate keys are
`BIGSERIAL`/`SERIAL`; all natural/business keys are kept alongside for
realism (e.g. `ticket_number`, `employee_code`).

## Dimensions

### dim_date
Grain: one row per calendar date, 2 years + buffer.
`date_key (PK, YYYYMMDD int)`, `full_date`, `day_of_week`, `day_name`,
`is_weekend`, `week_of_year`, `month`, `month_name`, `quarter`, `year`,
`is_indian_holiday`.

### dim_location
Grain: one row per business location.
`location_id (PK)`, `city`, `state`, `region (North/South/East/West)`,
`office_name`, `timezone` (all IST, kept for realism), `opened_date`.

### dim_department
Grain: one row per department.
`department_id (PK)`, `department_name`, `department_head_employee_id (FK→dim_employee, nullable)`.

### dim_team
Grain: one row per operational support team (30+).
`team_id (PK)`, `team_name`, `department_id (FK)`, `location_id (FK)`,
`team_lead_employee_id (FK→dim_employee, nullable)`, `team_type`
(Technical/Billing/Onboarding/Retention/Escalations/General), `created_date`.

### dim_employee
Grain: one row per employee (500+), SCD-1 (current state only, simplifies
scope — noted as a limitation).
`employee_id (PK)`, `employee_code`, `full_name`, `gender`, `date_of_birth`,
`hire_date`, `exit_date (nullable)`, `is_active`, `designation`
(Associate/Senior Associate/Team Lead/Manager), `department_id (FK)`,
`team_id (FK)`, `location_id (FK)`, `manager_employee_id (FK→self, nullable)`,
`shift_id (FK)`, `base_monthly_cost_inr`.

### dim_customer
Grain: one row per customer account (10,000+).
`customer_id (PK)`, `customer_code`, `account_name`, `industry`,
`customer_tier` (Platinum/Gold/Silver/Bronze), `region`,
`onboarded_date`, `is_active`.

### dim_category
Grain: one row per issue category/subcategory.
`category_id (PK)`, `category_name`, `subcategory_name`, `product_area`.

### dim_priority
Grain: one row per priority level (static, 4 rows: P1–P4).
`priority_id (PK)`, `priority_name`, `priority_rank`,
`default_sla_hours`.

### dim_shift
Grain: one row per shift definition.
`shift_id (PK)`, `shift_name` (Day/Evening/Night/US-Overlap),
`start_time`, `end_time`, `is_night_shift`.

### dim_sla_policy
Grain: one row per (priority × category) SLA policy version.
`sla_policy_id (PK)`, `priority_id (FK)`, `category_id (FK)`,
`response_sla_hours`, `resolution_sla_hours`, `effective_from`,
`effective_to (nullable)`.

---

## Facts

### fact_ticket
Grain: **one row per support ticket** (the core fact; 100,000+ rows).
`ticket_id (PK)`, `ticket_number (business key, may contain duplicates —
injected DQ issue)`, `customer_id (FK)`, `category_id (FK)`,
`priority_id (FK)`, `current_team_id (FK)`, `current_assignee_employee_id
(FK, nullable)`, `location_id (FK, origin)`, `sla_policy_id (FK)`,
`created_date_key (FK dim_date)`, `created_ts`, `first_response_ts
(nullable — missing in ~4% of rows)`, `resolved_ts (nullable)`,
`closed_ts (nullable)`, `status` (Open/In Progress/Pending
Customer/Escalated/Resolved/Closed/Reopened — includes some invalid
transitions as a DQ issue), `reopen_count`, `is_escalated`,
`sla_breached (nullable until evaluated)`, `channel`
(Email/Phone/Chat/Portal), `source_system`.

### fact_ticket_assignment_history
Grain: **one row per assignment/reassignment event** on a ticket.
`assignment_history_id (PK)`, `ticket_id (FK)`, `sequence_no`,
`assigned_employee_id (FK, nullable — orphaned in some rows)`,
`assigned_team_id (FK)`, `assigned_ts`, `unassigned_ts (nullable)`,
`reassignment_reason` (Initial/Load Balancing/Escalation/Skill
Mismatch/Shift Handover/Incorrect Routing).

### fact_sla_performance
Grain: **one row per ticket SLA evaluation** (response + resolution
checkpoints; some tickets have only one row if not yet resolved).
`sla_perf_id (PK)`, `ticket_id (FK)`, `sla_policy_id (FK)`,
`checkpoint_type` (Response/Resolution), `target_ts`, `actual_ts
(nullable)`, `is_breached`, `breach_minutes (nullable, can be negative =
early)`.

### fact_employee_workload
Grain: **one row per employee per calendar date** (daily workload
snapshot — large but tractable: ~500 employees × ~730 days).
`workload_id (PK)`, `employee_id (FK)`, `date_key (FK dim_date)`,
`tickets_open_start_of_day`, `tickets_assigned_during_day`,
`tickets_resolved_during_day`, `tickets_open_end_of_day`,
`hours_logged`, `is_on_leave`, `shift_id (FK)`.

### fact_customer_satisfaction
Grain: **one row per CSAT survey response** (sent on a subset of resolved
tickets).
`csat_id (PK)`, `ticket_id (FK)`, `customer_id (FK)`, `survey_sent_ts`,
`survey_response_ts (nullable — not all surveys answered)`,
`csat_score (1–5, nullable if unanswered)`, `nps_comment_flag`
(whether a free-text comment was left — text itself not modeled).

### fact_escalation
Grain: **one row per escalation event** (a ticket can escalate more than
once).
`escalation_id (PK)`, `ticket_id (FK)`, `escalated_from_team_id (FK)`,
`escalated_to_team_id (FK)`, `escalated_ts`, `escalation_reason`
(SLA Risk/Customer Request/Technical Complexity/VIP
Account/Repeat Reopen), `resolved_ts (nullable)`.

### fact_operational_cost
Grain: **one row per team per month**.
`cost_id (PK)`, `team_id (FK)`, `month_key (YYYYMM)`, `headcount_avg`,
`total_labor_cost_inr`, `overtime_cost_inr`, `tooling_cost_inr`,
`total_cost_inr`.

---

## Known Injected Data Quality Issues (by design, for ETL/cleaning demo)
| Issue | Location | Approx. rate |
|---|---|---|
| Missing `first_response_ts` | fact_ticket | ~4% |
| Duplicate `ticket_number` (same business key, two ticket_ids) | fact_ticket | ~0.6% |
| Orphaned `assigned_employee_id` (references inactive/non-existent employee) | fact_ticket_assignment_history | ~1.5% |
| Invalid status transitions (e.g. Closed → In Progress) | fact_ticket | ~0.8% |
| Missing SLA policy linkage (`sla_policy_id` null) | fact_ticket | ~1% |
| Unbalanced workload (synthetic skew, not random) | fact_employee_workload | structural, ~15% of employees |
| Negative/zero resolution duration (bad timestamps) | fact_ticket | ~0.3% |
