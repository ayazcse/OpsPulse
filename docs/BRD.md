# OpsPulse — Business Requirements Document
### Enterprise Workforce Productivity & SLA Intelligence Platform

**Prepared for:** VaultServe Technologies Pvt. Ltd. *(fictional company, synthetic data only)*
**Prepared by:** Data Analytics / BI Team
**Document status:** v1.0 — Baseline requirements

---

## 1. Background

VaultServe Technologies is a fictional Indian IT services and customer support
company operating multi-channel helpdesks for enterprise clients across
Bengaluru, Noida, Pune, Hyderabad, Chennai, and Gurugram. Customer issues are
logged as tickets, routed to support teams organized by department and
location, and tracked against SLA (Service Level Agreement) targets that vary
by priority and issue category.

Over the last two years, leadership has observed rising SLA breach rates,
inconsistent workload distribution across employees, and recurring ticket
reopens/escalations — but has no unified analytics layer to diagnose root
causes. This project (OpsPulse) builds that layer end-to-end: synthetic data
generation → relational warehouse → analysis → BI-ready output.

> **All data in this project is synthetic**, generated programmatically with
> a fixed random seed for reproducibility. No real company, employee,
> customer, or ticket data is used or represented.

---

## 2. Stakeholders & Their Requests

### 2.1 Operations Manager — Priya Nambiar (fictional)
- "I need to know *why* tickets are delayed — is it category, team, shift
  coverage, or a specific location?"
- "Show me SLA breach rate trends month over month, broken down by team and
  priority."
- "I want to catch tickets that are silently aging — not breached yet, but
  at risk."
- "Give me a view of reassignment churn — tickets bouncing between teams
  waste time."

### 2.2 Service Delivery Manager — Arvind Koshy (fictional)
- "Escalations are a leading indicator of client dissatisfaction — I need an
  escalation funnel: which categories/teams escalate most, and how fast are
  escalations resolved versus normal tickets?"
- "I need a clean CSAT (customer satisfaction) view tied to resolution time
  and reopens, not just an average score."
- "Cost per ticket and cost per resolved ticket, by team and department, so
  I can justify headcount asks."

### 2.3 HR / Workforce Manager — Meenal Despande (fictional)
- "Employee workload balance — are some agents handling 3x the tickets of
  others on the same team?"
- "Shift coverage vs. ticket inflow — are we understaffed on certain shifts
  or days of week?"
- "Attrition risk signals from workload + CSAT-linked-to-agent, without
  exposing anything sensitive — operational metrics only."

### 2.4 Cross-cutting requirements (all stakeholders)
- All dashboards/analyses must be reproducible from raw synthetic data via
  documented SQL/Python, no manual spreadsheet edits.
- The underlying data must include **realistic data quality problems**
  (missing timestamps, duplicates, bad status transitions, orphaned
  assignments) because the analytics layer must demonstrate real-world
  cleaning logic, not just query a pristine dataset.

---

## 3. Business Questions This Platform Must Answer

1. What is the overall and segmented (team/category/priority/location) SLA
   breach rate, and how is it trending over the last 2 years?
2. Which issue categories consume the most total and median resolution time?
3. Which teams/employees are over- or under-loaded relative to peers?
4. What ticket/employee/shift factors correlate with SLA breach and
   escalation?
5. How much does reassignment churn contribute to resolution delay?
6. What is the CSAT distribution, and how does it relate to resolution time,
   reopens, and escalations?
7. What is the operational cost per ticket / per resolved ticket / per SLA
   breach, by team and department?
8. Where are the data quality issues concentrated, and how much do they
   affect the reliability of the above metrics if left uncleaned?

---

## 4. Scope

**In scope:** synthetic data generation, relational (PostgreSQL) warehouse
design, data cleaning/ETL logic, SQL + Python analysis answering the
questions in Section 3, and summary visual/BI output (charts + a metrics
summary suitable for a BI tool or dashboard).

**Out of scope:** a live ticketing application/UI, chatbot, real-time
pipelines, authentication, or production deployment. This is a Data Analyst
portfolio project, not a full-stack product.

---

## 5. Success Criteria

- Dataset meets scale targets: 100,000+ tickets, 500+ employees, 30+ teams,
  10,000+ customers, 2+ years of activity, with documented, seeded
  generation logic.
- PostgreSQL schema is in 3NF-appropriate star-schema form (fact/dimension),
  loadable via provided DDL + load scripts.
- Known data quality issues are injected, documented, and specifically
  profiled/cleaned in the analysis layer (not silently ignored).
- All 8 business questions in Section 3 have a corresponding, reproducible
  analysis artifact.

---

## 6. Next Documents In This Build
1. `schema/data_dictionary.md` — full entity list, grain, and relationships.
2. `sql/schema.sql` — PostgreSQL DDL (dimensions + facts, constraints,
   indexes).
3. `generators/generate_opspulse_data.py` — seeded synthetic data generator.
4. `sql/load.sql` / loader script — COPY-based bulk load.
5. `analysis/` — cleaning + the 8 business-question analyses.
