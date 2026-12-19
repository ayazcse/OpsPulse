-- =====================================================================
-- OpsPulse — bulk load into PostgreSQL from the generated CSVs.
-- Run AFTER schema.sql. Adjust the path below to wherever you copied
-- the data/raw/*.csv files on the machine running psql.
--
-- Usage:
--   psql -d your_database -v raw_path='/absolute/path/to/data/raw' -f load.sql
-- =====================================================================

SET search_path TO opspulse;

\set raw :raw_path

\copy dim_date FROM :'raw_path/dim_date.csv' WITH (FORMAT csv, HEADER true)
\copy dim_location FROM :'raw_path/dim_location.csv' WITH (FORMAT csv, HEADER true)
\copy dim_shift FROM :'raw_path/dim_shift.csv' WITH (FORMAT csv, HEADER true)
\copy dim_priority FROM :'raw_path/dim_priority.csv' WITH (FORMAT csv, HEADER true)
\copy dim_category FROM :'raw_path/dim_category.csv' WITH (FORMAT csv, HEADER true)
\copy dim_department (department_id, department_name) FROM :'raw_path/dim_department.csv' WITH (FORMAT csv, HEADER true)
\copy dim_team (team_id, team_name, department_id, location_id, team_type, created_date) FROM :'raw_path/dim_team.csv' WITH (FORMAT csv, HEADER true)
\copy dim_employee FROM :'raw_path/dim_employee.csv' WITH (FORMAT csv, HEADER true)

-- second pass: backfill self-referential / cross-referential FKs that were
-- intentionally left out of the first pass (dim_team.team_lead_employee_id,
-- dim_department.department_head_employee_id) by re-importing just those
-- columns via a staging table, since \copy can't partially update.
CREATE TEMP TABLE stg_team_leads (team_id INT, team_lead_employee_id INT);
\copy stg_team_leads FROM :'raw_path/dim_team.csv' WITH (FORMAT csv, HEADER true, FORCE NOT NULL team_id)
UPDATE dim_team t SET team_lead_employee_id = s.team_lead_employee_id
FROM stg_team_leads s WHERE t.team_id = s.team_id AND s.team_lead_employee_id IS NOT NULL;

CREATE TEMP TABLE stg_dept_heads (department_id INT, department_head_employee_id INT);
\copy stg_dept_heads FROM :'raw_path/dim_department.csv' WITH (FORMAT csv, HEADER true)
UPDATE dim_department d SET department_head_employee_id = s.department_head_employee_id
FROM stg_dept_heads s WHERE d.department_id = s.department_id AND s.department_head_employee_id IS NOT NULL;

\copy dim_customer FROM :'raw_path/dim_customer.csv' WITH (FORMAT csv, HEADER true)
\copy dim_sla_policy FROM :'raw_path/dim_sla_policy.csv' WITH (FORMAT csv, HEADER true)

\copy fact_ticket FROM :'raw_path/fact_ticket.csv' WITH (FORMAT csv, HEADER true)
\copy fact_ticket_assignment_history FROM :'raw_path/fact_ticket_assignment_history.csv' WITH (FORMAT csv, HEADER true)
\copy fact_sla_performance FROM :'raw_path/fact_sla_performance.csv' WITH (FORMAT csv, HEADER true)
\copy fact_employee_workload FROM :'raw_path/fact_employee_workload.csv' WITH (FORMAT csv, HEADER true)
\copy fact_customer_satisfaction FROM :'raw_path/fact_customer_satisfaction.csv' WITH (FORMAT csv, HEADER true)
\copy fact_escalation FROM :'raw_path/fact_escalation.csv' WITH (FORMAT csv, HEADER true)
\copy fact_operational_cost FROM :'raw_path/fact_operational_cost.csv' WITH (FORMAT csv, HEADER true)

-- Reset sequences to max(id)+1 after explicit-id loads
SELECT setval('dim_location_location_id_seq', (SELECT MAX(location_id) FROM dim_location));
SELECT setval('dim_shift_shift_id_seq', (SELECT MAX(shift_id) FROM dim_shift));
SELECT setval('dim_priority_priority_id_seq', (SELECT MAX(priority_id) FROM dim_priority));
SELECT setval('dim_category_category_id_seq', (SELECT MAX(category_id) FROM dim_category));
SELECT setval('dim_department_department_id_seq', (SELECT MAX(department_id) FROM dim_department));
SELECT setval('dim_team_team_id_seq', (SELECT MAX(team_id) FROM dim_team));
SELECT setval('dim_employee_employee_id_seq', (SELECT MAX(employee_id) FROM dim_employee));
SELECT setval('dim_customer_customer_id_seq', (SELECT MAX(customer_id) FROM dim_customer));
SELECT setval('dim_sla_policy_sla_policy_id_seq', (SELECT MAX(sla_policy_id) FROM dim_sla_policy));
SELECT setval('fact_ticket_ticket_id_seq', (SELECT MAX(ticket_id) FROM fact_ticket));
SELECT setval('fact_ticket_assignment_history_assignment_history_id_seq', (SELECT MAX(assignment_history_id) FROM fact_ticket_assignment_history));
SELECT setval('fact_sla_performance_sla_perf_id_seq', (SELECT MAX(sla_perf_id) FROM fact_sla_performance));
SELECT setval('fact_employee_workload_workload_id_seq', (SELECT MAX(workload_id) FROM fact_employee_workload));
SELECT setval('fact_customer_satisfaction_csat_id_seq', (SELECT MAX(csat_id) FROM fact_customer_satisfaction));
SELECT setval('fact_escalation_escalation_id_seq', (SELECT MAX(escalation_id) FROM fact_escalation));
SELECT setval('fact_operational_cost_cost_id_seq', (SELECT MAX(cost_id) FROM fact_operational_cost));
