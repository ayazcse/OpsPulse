-- =====================================================================
-- OpsPulse — Enterprise Workforce Productivity & SLA Intelligence
-- PostgreSQL Schema (DDL)
-- All data is SYNTHETIC. See docs/BRD.md and schema/data_dictionary.md.
-- =====================================================================

CREATE SCHEMA IF NOT EXISTS opspulse;
SET search_path TO opspulse;

-- =====================================================================
-- DIMENSIONS
-- =====================================================================

CREATE TABLE dim_date (
    date_key            INT PRIMARY KEY,            -- YYYYMMDD
    full_date            DATE NOT NULL UNIQUE,
    day_of_week          SMALLINT NOT NULL,
    day_name             VARCHAR(10) NOT NULL,
    is_weekend           BOOLEAN NOT NULL,
    week_of_year         SMALLINT NOT NULL,
    month                SMALLINT NOT NULL,
    month_name           VARCHAR(10) NOT NULL,
    quarter              SMALLINT NOT NULL,
    year                 SMALLINT NOT NULL,
    is_indian_holiday    BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE dim_location (
    location_id          SERIAL PRIMARY KEY,
    city                 VARCHAR(50) NOT NULL,
    state                VARCHAR(50) NOT NULL,
    region               VARCHAR(20) NOT NULL,
    office_name          VARCHAR(100) NOT NULL,
    timezone             VARCHAR(20) NOT NULL DEFAULT 'Asia/Kolkata',
    opened_date          DATE NOT NULL
);

CREATE TABLE dim_shift (
    shift_id             SERIAL PRIMARY KEY,
    shift_name           VARCHAR(30) NOT NULL,
    start_time           TIME NOT NULL,
    end_time             TIME NOT NULL,
    is_night_shift       BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE dim_priority (
    priority_id          SERIAL PRIMARY KEY,
    priority_name        VARCHAR(10) NOT NULL,
    priority_rank        SMALLINT NOT NULL,
    default_sla_hours    NUMERIC(6,2) NOT NULL
);

CREATE TABLE dim_category (
    category_id          SERIAL PRIMARY KEY,
    category_name        VARCHAR(80) NOT NULL,
    subcategory_name     VARCHAR(80) NOT NULL,
    product_area         VARCHAR(80) NOT NULL
);

CREATE TABLE dim_department (
    department_id        SERIAL PRIMARY KEY,
    department_name      VARCHAR(100) NOT NULL,
    department_head_employee_id INT  -- FK added after dim_employee exists
);

CREATE TABLE dim_team (
    team_id              SERIAL PRIMARY KEY,
    team_name            VARCHAR(100) NOT NULL,
    department_id        INT NOT NULL REFERENCES dim_department(department_id),
    location_id          INT NOT NULL REFERENCES dim_location(location_id),
    team_lead_employee_id INT,       -- FK added after dim_employee exists
    team_type            VARCHAR(30) NOT NULL,
    created_date          DATE NOT NULL
);

CREATE TABLE dim_employee (
    employee_id          SERIAL PRIMARY KEY,
    employee_code        VARCHAR(20) NOT NULL UNIQUE,
    full_name            VARCHAR(100) NOT NULL,
    gender               VARCHAR(10),
    date_of_birth        DATE,
    hire_date            DATE NOT NULL,
    exit_date            DATE,
    is_active            BOOLEAN NOT NULL DEFAULT TRUE,
    designation          VARCHAR(30) NOT NULL,
    department_id        INT NOT NULL REFERENCES dim_department(department_id),
    team_id              INT NOT NULL REFERENCES dim_team(team_id),
    location_id          INT NOT NULL REFERENCES dim_location(location_id),
    manager_employee_id  INT REFERENCES dim_employee(employee_id),
    shift_id             INT NOT NULL REFERENCES dim_shift(shift_id),
    base_monthly_cost_inr NUMERIC(10,2) NOT NULL
);

ALTER TABLE dim_department
    ADD CONSTRAINT fk_dept_head FOREIGN KEY (department_head_employee_id)
    REFERENCES dim_employee(employee_id);

ALTER TABLE dim_team
    ADD CONSTRAINT fk_team_lead FOREIGN KEY (team_lead_employee_id)
    REFERENCES dim_employee(employee_id);

CREATE TABLE dim_customer (
    customer_id          SERIAL PRIMARY KEY,
    customer_code        VARCHAR(20) NOT NULL UNIQUE,
    account_name         VARCHAR(150) NOT NULL,
    industry             VARCHAR(60) NOT NULL,
    customer_tier        VARCHAR(20) NOT NULL,
    region               VARCHAR(20) NOT NULL,
    onboarded_date        DATE NOT NULL,
    is_active            BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE dim_sla_policy (
    sla_policy_id        SERIAL PRIMARY KEY,
    priority_id          INT NOT NULL REFERENCES dim_priority(priority_id),
    category_id          INT NOT NULL REFERENCES dim_category(category_id),
    response_sla_hours   NUMERIC(6,2) NOT NULL,
    resolution_sla_hours NUMERIC(6,2) NOT NULL,
    effective_from       DATE NOT NULL,
    effective_to         DATE
);

-- =====================================================================
-- FACTS
-- =====================================================================

CREATE TABLE fact_ticket (
    ticket_id                    BIGSERIAL PRIMARY KEY,
    ticket_number                VARCHAR(30) NOT NULL,   -- intentionally NOT unique (DQ: duplicates)
    customer_id                  INT NOT NULL REFERENCES dim_customer(customer_id),
    category_id                  INT NOT NULL REFERENCES dim_category(category_id),
    priority_id                  INT NOT NULL REFERENCES dim_priority(priority_id),
    current_team_id              INT NOT NULL REFERENCES dim_team(team_id),
    current_assignee_employee_id INT REFERENCES dim_employee(employee_id),
    location_id                  INT NOT NULL REFERENCES dim_location(location_id),
    sla_policy_id                INT REFERENCES dim_sla_policy(sla_policy_id),  -- nullable: DQ issue
    created_date_key              INT NOT NULL REFERENCES dim_date(date_key),
    created_ts                   TIMESTAMP NOT NULL,
    first_response_ts            TIMESTAMP,              -- nullable: DQ issue
    resolved_ts                  TIMESTAMP,
    closed_ts                    TIMESTAMP,
    status                       VARCHAR(20) NOT NULL,
    reopen_count                 SMALLINT NOT NULL DEFAULT 0,
    is_escalated                 BOOLEAN NOT NULL DEFAULT FALSE,
    sla_breached                 BOOLEAN,
    channel                      VARCHAR(20) NOT NULL,
    source_system                VARCHAR(30) NOT NULL
);

CREATE INDEX idx_ticket_created ON fact_ticket(created_date_key);
CREATE INDEX idx_ticket_team ON fact_ticket(current_team_id);
CREATE INDEX idx_ticket_customer ON fact_ticket(customer_id);
CREATE INDEX idx_ticket_number ON fact_ticket(ticket_number);

CREATE TABLE fact_ticket_assignment_history (
    assignment_history_id        BIGSERIAL PRIMARY KEY,
    ticket_id                    BIGINT NOT NULL REFERENCES fact_ticket(ticket_id),
    sequence_no                  SMALLINT NOT NULL,
    assigned_employee_id         INT,                    -- nullable, not strictly FK-enforced (DQ: orphans)
    assigned_team_id             INT NOT NULL REFERENCES dim_team(team_id),
    assigned_ts                   TIMESTAMP NOT NULL,
    unassigned_ts                 TIMESTAMP,
    reassignment_reason          VARCHAR(40) NOT NULL
);

CREATE INDEX idx_assign_ticket ON fact_ticket_assignment_history(ticket_id);

CREATE TABLE fact_sla_performance (
    sla_perf_id                  BIGSERIAL PRIMARY KEY,
    ticket_id                    BIGINT NOT NULL REFERENCES fact_ticket(ticket_id),
    sla_policy_id                INT REFERENCES dim_sla_policy(sla_policy_id),
    checkpoint_type              VARCHAR(20) NOT NULL,   -- Response / Resolution
    target_ts                    TIMESTAMP NOT NULL,
    actual_ts                    TIMESTAMP,
    is_breached                  BOOLEAN NOT NULL,
    breach_minutes                INT
);

CREATE INDEX idx_slaperf_ticket ON fact_sla_performance(ticket_id);

CREATE TABLE fact_employee_workload (
    workload_id                  BIGSERIAL PRIMARY KEY,
    employee_id                  INT NOT NULL REFERENCES dim_employee(employee_id),
    date_key                     INT NOT NULL REFERENCES dim_date(date_key),
    tickets_open_start_of_day     INT NOT NULL DEFAULT 0,
    tickets_assigned_during_day   INT NOT NULL DEFAULT 0,
    tickets_resolved_during_day   INT NOT NULL DEFAULT 0,
    tickets_open_end_of_day       INT NOT NULL DEFAULT 0,
    hours_logged                 NUMERIC(4,2) NOT NULL DEFAULT 0,
    is_on_leave                   BOOLEAN NOT NULL DEFAULT FALSE,
    shift_id                     INT NOT NULL REFERENCES dim_shift(shift_id),
    UNIQUE(employee_id, date_key)
);

CREATE INDEX idx_workload_emp_date ON fact_employee_workload(employee_id, date_key);

CREATE TABLE fact_customer_satisfaction (
    csat_id                      BIGSERIAL PRIMARY KEY,
    ticket_id                    BIGINT NOT NULL REFERENCES fact_ticket(ticket_id),
    customer_id                  INT NOT NULL REFERENCES dim_customer(customer_id),
    survey_sent_ts                TIMESTAMP NOT NULL,
    survey_response_ts            TIMESTAMP,
    csat_score                   SMALLINT CHECK (csat_score BETWEEN 1 AND 5),
    nps_comment_flag             BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE INDEX idx_csat_ticket ON fact_customer_satisfaction(ticket_id);

CREATE TABLE fact_escalation (
    escalation_id                BIGSERIAL PRIMARY KEY,
    ticket_id                    BIGINT NOT NULL REFERENCES fact_ticket(ticket_id),
    escalated_from_team_id        INT NOT NULL REFERENCES dim_team(team_id),
    escalated_to_team_id          INT NOT NULL REFERENCES dim_team(team_id),
    escalated_ts                 TIMESTAMP NOT NULL,
    escalation_reason            VARCHAR(40) NOT NULL,
    resolved_ts                  TIMESTAMP
);

CREATE INDEX idx_escalation_ticket ON fact_escalation(ticket_id);

CREATE TABLE fact_operational_cost (
    cost_id                      BIGSERIAL PRIMARY KEY,
    team_id                      INT NOT NULL REFERENCES dim_team(team_id),
    month_key                    INT NOT NULL,            -- YYYYMM
    headcount_avg                 NUMERIC(6,2) NOT NULL,
    total_labor_cost_inr          NUMERIC(14,2) NOT NULL,
    overtime_cost_inr             NUMERIC(14,2) NOT NULL,
    tooling_cost_inr              NUMERIC(14,2) NOT NULL,
    total_cost_inr                NUMERIC(14,2) NOT NULL,
    UNIQUE(team_id, month_key)
);

CREATE INDEX idx_cost_team_month ON fact_operational_cost(team_id, month_key);
