-- =====================================================================
-- OpsPulse — SQL answering the 8 business questions from docs/BRD.md
-- Run against either DuckDB (analysis/build_duckdb.py) or a PostgreSQL
-- instance loaded via sql/schema.sql + sql/load.sql + sql/cleaning_views.sql.
-- =====================================================================

-- Q1a. Overall SLA breach rate (resolution checkpoint, evaluated tickets only)
-- name: q1_overall_breach_rate
SELECT
    COUNT(*) AS evaluated_tickets,
    ROUND(100.0 * SUM(CASE WHEN sla_breached THEN 1 ELSE 0 END) / COUNT(*), 2) AS breach_rate_pct
FROM vw_ticket_analysis
WHERE sla_breached IS NOT NULL;

-- Q1b. SLA breach rate trend by month
-- name: q1_breach_trend_monthly
SELECT
    DATE_TRUNC('month', created_ts) AS month,
    COUNT(*) AS evaluated_tickets,
    ROUND(100.0 * SUM(CASE WHEN sla_breached THEN 1 ELSE 0 END) / COUNT(*), 2) AS breach_rate_pct
FROM vw_ticket_analysis
WHERE sla_breached IS NOT NULL
GROUP BY 1 ORDER BY 1;

-- Q1c. SLA breach rate by team (worst offenders)
-- name: q1_breach_by_team
SELECT
    tm.team_name, tm.team_type,
    COUNT(*) AS evaluated_tickets,
    ROUND(100.0 * SUM(CASE WHEN t.sla_breached THEN 1 ELSE 0 END) / COUNT(*), 2) AS breach_rate_pct
FROM vw_ticket_analysis t
JOIN dim_team tm ON tm.team_id = t.current_team_id
WHERE t.sla_breached IS NOT NULL
GROUP BY 1, 2
HAVING COUNT(*) >= 200
ORDER BY breach_rate_pct DESC;

-- Q1d. SLA breach rate by priority
-- name: q1_breach_by_priority
SELECT
    p.priority_name,
    COUNT(*) AS evaluated_tickets,
    ROUND(100.0 * SUM(CASE WHEN t.sla_breached THEN 1 ELSE 0 END) / COUNT(*), 2) AS breach_rate_pct
FROM vw_ticket_analysis t
JOIN dim_priority p ON p.priority_id = t.priority_id
WHERE t.sla_breached IS NOT NULL
GROUP BY 1, p.priority_rank ORDER BY p.priority_rank;

-- Q2. Resolution time (total & median hours) by issue category
-- name: q2_resolution_by_category
SELECT
    cat.category_name,
    COUNT(*) AS resolved_tickets,
    ROUND(SUM(t.resolution_hours), 0) AS total_resolution_hours,
    ROUND(MEDIAN(t.resolution_hours), 2) AS median_resolution_hours,
    ROUND(AVG(t.resolution_hours), 2) AS mean_resolution_hours
FROM vw_ticket_analysis t
JOIN dim_category cat ON cat.category_id = t.category_id
WHERE t.resolution_hours IS NOT NULL
GROUP BY 1
ORDER BY total_resolution_hours DESC;

-- Q3. Employee workload balance — tickets resolved per employee (avg/day),
-- flags employees far from their team's median (imbalance signal)
-- name: q3_workload_balance_by_employee
WITH per_emp AS (
    SELECT
        w.employee_id,
        e.full_name, e.team_id, tm.team_name,
        AVG(w.tickets_assigned_during_day) AS avg_daily_assigned,
        AVG(w.tickets_resolved_during_day) AS avg_daily_resolved
    FROM fact_employee_workload w
    JOIN dim_employee e ON e.employee_id = w.employee_id
    JOIN dim_team tm ON tm.team_id = e.team_id
    GROUP BY 1, 2, 3, 4
),
team_median AS (
    SELECT team_id, MEDIAN(avg_daily_assigned) AS team_median_assigned
    FROM per_emp GROUP BY 1
)
SELECT
    p.team_name, p.full_name,
    ROUND(p.avg_daily_assigned, 2) AS avg_daily_assigned,
    ROUND(tmed.team_median_assigned, 2) AS team_median_assigned,
    ROUND(p.avg_daily_assigned / NULLIF(tmed.team_median_assigned, 0), 2) AS ratio_to_team_median
FROM per_emp p
JOIN team_median tmed ON tmed.team_id = p.team_id
ORDER BY ratio_to_team_median DESC;

-- Q3b. Team-level workload balance summary (coefficient of variation)
-- name: q3_workload_balance_by_team
WITH per_emp AS (
    SELECT e.team_id, w.employee_id, AVG(w.tickets_assigned_during_day) AS avg_daily_assigned
    FROM fact_employee_workload w
    JOIN dim_employee e ON e.employee_id = w.employee_id
    GROUP BY 1, 2
)
SELECT
    tm.team_name,
    COUNT(*) AS employees,
    ROUND(AVG(avg_daily_assigned), 2) AS mean_daily_assigned,
    ROUND(STDDEV(avg_daily_assigned), 2) AS stddev_daily_assigned,
    ROUND(STDDEV(avg_daily_assigned) / NULLIF(AVG(avg_daily_assigned), 0), 2) AS coeff_of_variation
FROM per_emp pe
JOIN dim_team tm ON tm.team_id = pe.team_id
GROUP BY 1
ORDER BY coeff_of_variation DESC;

-- Q4. Factors correlated with SLA breach: shift (night vs day) and reassignment count
-- name: q4_breach_by_shift
SELECT
    sh.shift_name, sh.is_night_shift,
    COUNT(*) AS evaluated_tickets,
    ROUND(100.0 * SUM(CASE WHEN t.sla_breached THEN 1 ELSE 0 END) / COUNT(*), 2) AS breach_rate_pct
FROM vw_ticket_analysis t
JOIN dim_employee e ON e.employee_id = t.current_assignee_employee_id
JOIN dim_shift sh ON sh.shift_id = e.shift_id
WHERE t.sla_breached IS NOT NULL
GROUP BY 1, 2 ORDER BY breach_rate_pct DESC;

-- Q5. Reassignment churn vs resolution delay
-- name: q5_reassignment_vs_resolution
WITH reassign_counts AS (
    SELECT ticket_id, COUNT(*) AS assignment_events
    FROM fact_ticket_assignment_history
    GROUP BY 1
)
SELECT
    CASE WHEN rc.assignment_events = 1 THEN '1 (no reassignment)'
         WHEN rc.assignment_events = 2 THEN '2'
         WHEN rc.assignment_events = 3 THEN '3'
         ELSE '4+' END AS assignment_events_bucket,
    COUNT(*) AS tickets,
    ROUND(AVG(t.resolution_hours), 2) AS avg_resolution_hours,
    ROUND(100.0 * SUM(CASE WHEN t.sla_breached THEN 1 ELSE 0 END)
          / NULLIF(SUM(CASE WHEN t.sla_breached IS NOT NULL THEN 1 ELSE 0 END), 0), 2) AS breach_rate_pct
FROM vw_ticket_analysis t
JOIN reassign_counts rc ON rc.ticket_id = t.ticket_id
WHERE t.resolution_hours IS NOT NULL
GROUP BY 1
ORDER BY 1;

-- Q6a. CSAT distribution
-- name: q6_csat_distribution
SELECT csat_score, COUNT(*) AS responses
FROM fact_customer_satisfaction
WHERE csat_score IS NOT NULL
GROUP BY 1 ORDER BY 1;

-- Q6b. CSAT vs resolution time / reopens / escalation
-- name: q6_csat_vs_factors
SELECT
    CASE WHEN t.resolution_hours <= 8 THEN '0-8h'
         WHEN t.resolution_hours <= 24 THEN '8-24h'
         WHEN t.resolution_hours <= 72 THEN '24-72h'
         ELSE '72h+' END AS resolution_bucket,
    t.reopen_count,
    t.is_escalated,
    COUNT(*) AS tickets,
    ROUND(AVG(c.csat_score), 2) AS avg_csat
FROM fact_customer_satisfaction c
JOIN vw_ticket_analysis t ON t.ticket_id = c.ticket_id
WHERE c.csat_score IS NOT NULL AND t.resolution_hours IS NOT NULL
GROUP BY 1, 2, 3
ORDER BY 1, 2, 3;

-- Q7. Operational cost per ticket / per resolved ticket / per breach, by team & department
-- name: q7_cost_efficiency_by_team
WITH ticket_counts AS (
    SELECT
        current_team_id AS team_id,
        COUNT(*) AS total_tickets,
        SUM(CASE WHEN resolution_hours IS NOT NULL THEN 1 ELSE 0 END) AS resolved_tickets,
        SUM(CASE WHEN sla_breached THEN 1 ELSE 0 END) AS breached_tickets
    FROM vw_ticket_analysis
    GROUP BY 1
),
cost_by_team AS (
    SELECT team_id, SUM(total_cost_inr) AS total_cost_inr
    FROM fact_operational_cost GROUP BY 1
)
SELECT
    tm.team_name, dep.department_name,
    tc.total_tickets, tc.resolved_tickets, tc.breached_tickets,
    ROUND(cb.total_cost_inr, 0) AS total_cost_inr,
    ROUND(cb.total_cost_inr / NULLIF(tc.total_tickets, 0), 2) AS cost_per_ticket_inr,
    ROUND(cb.total_cost_inr / NULLIF(tc.resolved_tickets, 0), 2) AS cost_per_resolved_ticket_inr,
    ROUND(cb.total_cost_inr / NULLIF(tc.breached_tickets, 0), 2) AS cost_per_breach_inr
FROM ticket_counts tc
JOIN cost_by_team cb ON cb.team_id = tc.team_id
JOIN dim_team tm ON tm.team_id = tc.team_id
JOIN dim_department dep ON dep.department_id = tm.department_id
ORDER BY cost_per_resolved_ticket_inr DESC;

-- Q8. Data quality issue profile (rates, for the cleaning-layer writeup)
-- name: q8_data_quality_profile
SELECT
    COUNT(*) AS total_tickets,
    SUM(CASE WHEN flag_missing_first_response THEN 1 ELSE 0 END) AS missing_first_response,
    SUM(CASE WHEN flag_missing_sla_policy THEN 1 ELSE 0 END) AS missing_sla_policy,
    SUM(CASE WHEN flag_bad_duration THEN 1 ELSE 0 END) AS bad_duration,
    SUM(CASE WHEN flag_invalid_status THEN 1 ELSE 0 END) AS invalid_status,
    (SELECT COUNT(*) FROM (SELECT ticket_number FROM fact_ticket GROUP BY 1 HAVING COUNT(*) > 1) d) AS duplicated_ticket_numbers,
    (SELECT COUNT(*) FROM vw_assignment_clean WHERE flag_orphan_employee) AS orphaned_assignments
FROM vw_ticket_clean;
