-- =====================================================================
-- OpsPulse — cleaning / conformance views.
-- These sit on top of the raw fact_ticket (and related) tables and
-- resolve the data quality issues documented in schema/data_dictionary.md,
-- without mutating the raw layer (so the raw layer stays available for
-- a "garbage-in" demonstration if needed).
-- =====================================================================

CREATE OR REPLACE VIEW vw_ticket_clean AS
SELECT
    t.*,
    -- flag + null out non-positive resolution durations rather than silently keep them
    CASE WHEN t.resolved_ts IS NOT NULL AND t.resolved_ts <= t.created_ts
         THEN NULL ELSE t.resolved_ts END AS resolved_ts_clean,
    CASE WHEN t.resolved_ts IS NOT NULL AND t.resolved_ts <= t.created_ts
         THEN TRUE ELSE FALSE END AS flag_bad_duration,
    -- flag invalid status/timestamp contradictions instead of trusting status verbatim
    CASE WHEN t.status = 'Closed' AND t.resolved_ts IS NULL THEN TRUE
         WHEN t.status = 'Open' AND t.resolved_ts IS NOT NULL THEN TRUE
         ELSE FALSE END AS flag_invalid_status,
    CASE WHEN t.sla_policy_id IS NULL THEN TRUE ELSE FALSE END AS flag_missing_sla_policy,
    CASE WHEN t.first_response_ts IS NULL THEN TRUE ELSE FALSE END AS flag_missing_first_response
FROM fact_ticket t;

-- De-duplicated ticket_number view: keeps the earliest ticket_id per
-- ticket_number, flags the rest as duplicates for review rather than
-- deleting them outright.
CREATE OR REPLACE VIEW vw_ticket_dedup_flagged AS
SELECT
    *,
    ROW_NUMBER() OVER (PARTITION BY ticket_number ORDER BY ticket_id) AS dup_seq,
    COUNT(*) OVER (PARTITION BY ticket_number) AS dup_count
FROM fact_ticket;

-- Analysis-ready ticket view: bad rows excluded from duration-based metrics
-- (flagged, not deleted) and resolution hours pre-computed.
CREATE OR REPLACE VIEW vw_ticket_analysis AS
SELECT
    c.*,
    CASE WHEN c.flag_bad_duration OR c.flag_invalid_status THEN NULL
         ELSE EXTRACT(EPOCH FROM (c.resolved_ts_clean - c.created_ts)) / 3600.0
    END AS resolution_hours,
    CASE WHEN c.first_response_ts IS NOT NULL
         THEN EXTRACT(EPOCH FROM (c.first_response_ts - c.created_ts)) / 3600.0
    END AS first_response_hours
FROM vw_ticket_clean c;

-- Assignment history with orphaned employee references flagged
CREATE OR REPLACE VIEW vw_assignment_clean AS
SELECT
    a.*,
    CASE WHEN a.assigned_employee_id IS NOT NULL
              AND a.assigned_employee_id NOT IN (SELECT employee_id FROM dim_employee)
         THEN TRUE ELSE FALSE END AS flag_orphan_employee
FROM fact_ticket_assignment_history a;
