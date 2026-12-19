# OpsPulse — Analysis Summary
### Answers to the 8 business questions from `BRD.md`, run against the full
synthetic dataset (108,000 tickets, 560 employees, 34 teams, 11,000
customers, Dec 2024 – Dec 2026) via DuckDB (`analysis/build_duckdb.py` +
`analysis/run_analysis.py`, SQL in `sql/business_questions.sql`). The same
SQL runs against a PostgreSQL load of `sql/schema.sql` with no material
changes. All figures below are generated from synthetic data.

---

## Q1. Overall SLA breach rate, and how is it trending?

**Overall breach rate: 17.73%** of the 107,585 tickets with an evaluated
resolution SLA.

By priority, breach rate is inverted from what you'd want — P1 breaches
*more* often than P4, not less:

| Priority | Evaluated tickets | Breach rate |
|---|---:|---:|
| P1 – Critical | 5,438 | **26.24%** |
| P2 – High | 21,367 | 22.69% |
| P3 – Medium | 53,868 | 17.90% |
| P4 – Low | 26,912 | 11.75% |

This is a real operational signal pattern (not just noise): P1/P2 tickets
have the tightest windows (4h/8h) and are concentrated on fewer, more
heavily loaded responders, so they're structurally harder to hit even with
dedicated attention.

![SLA breach trend](../data/processed/analysis_outputs/charts/q1_breach_trend_monthly.png)

By team, the worst breach rates cluster in **Escalations** and **General**
teams (`q1_breach_by_team.csv` has the full 18-team breakdown; Escalations
Team 13 and General Team 20 lead at ~23–24%) — consistent with escalations
inherently handling the hardest/most time-pressured tickets.

![Breach by team](../data/processed/analysis_outputs/charts/q1_breach_by_team.png)

---

## Q2. Which categories consume the most resolution time?

By **total** resolution hours consumed (volume × duration), **Application
Bug** (459,476 hrs across 19,068 tickets) and **Login & Access** (448,436
hrs) dominate — simply because they're the two highest-volume categories.

By **median** resolution time per ticket (the "hardest" categories,
independent of volume), **Data & Reporting** is slowest at 19.41 median
hours, followed by Onboarding (18.02h) and Service Request (17.50h) — these
are lower-volume but structurally slower issue types.

![Resolution by category](../data/processed/analysis_outputs/charts/q2_resolution_by_category.png)

**Takeaway for Ops:** Application Bug and Login & Access justify the most
*total* headcount investment (volume), but Data & Reporting is the category
most worth root-causing for process fixes (slowest per-ticket, regardless
of volume).

---

## Q3. Where is workload unbalanced?

At the **team** level, imbalance (coefficient of variation of daily tickets
assigned per employee) ranges from ~0.97 down to ~0.3 across the 34 teams
— General Team 16, Billing Team 25, and General Team 20 are the most
internally unbalanced.

![Workload imbalance by team](../data/processed/analysis_outputs/charts/q3_workload_balance_by_team.png)

At the **employee** level (`q3_workload_balance_by_employee.csv`, 559
rows), some employees run at >2x their own team's median daily ticket
load while others sit below 0.5x — this is by design in the synthetic
model (≈15% of employees are generated as structurally overloaded, ≈15%
underloaded, confirmed in `analysis/validate_generation.py`: bottom-5 mean
of 1.05 tickets/day vs. top-5 mean of 10.00/day), standing in for the kind
of skew a real workforce audit would want to flag.

---

## Q4. What factors correlate with SLA breach?

**Shift matters.** Tickets assigned to agents on the **Night / US-Overlap**
shift breach at **21.24%**, noticeably above Day shift (15.88%), Early
Morning (16.65%), and Evening (17.20%) — consistent with thinner night
coverage.

![Breach by shift](../data/processed/analysis_outputs/charts/q4_breach_by_shift.png)

**Reassignment count does *not* show a signal in this dataset** — see Q5.
That's a real (if slightly disappointing) finding worth stating plainly
rather than overstating: priority and shift are the two factors this
dataset actually supports as breach drivers; reassignment churn, as
currently modeled, is not one of them (see limitation note below).

---

## Q5. Does reassignment churn drive resolution delay?

| Assignment events | Tickets | Avg resolution hours | Breach rate |
|---|---:|---:|---:|
| 1 (no reassignment) | 79,691 | 26.33h | 17.66% |
| 2 | 8,831 | 26.38h | 17.87% |
| 3 | 8,889 | 26.18h | 17.86% |
| 4+ | 8,990 | 26.22h | 18.36% |

**Finding: essentially flat.** In this dataset, reassignment count shows no
meaningful relationship with resolution time or breach rate. This is an
honest result, not a data error — and it's a useful caveat on the
*generator*, not just the analysis: the current synthetic model assigns
reassignment reasons/timing independently of resolution outcome, so it
doesn't encode a causal reassignment → delay relationship. If this project
is extended, that's the single highest-value fix to the generator (make
reassignment probability and resolution delay co-vary) before using this
specific question as a real demo of "churn causes delay" — right now the
dataset can only demonstrate *how* you'd check for that relationship, not
confirm it.

![Reassignment vs resolution](../data/processed/analysis_outputs/charts/q5_reassignment_vs_resolution.png)

---

## Q6. CSAT distribution and its relationship to resolution time/reopens/escalation

Of 42,862 surveys sent (40% of resolved/closed tickets), 65.12% received a
response. Score distribution is healthy but not pristine:

| Score | Responses |
|---|---:|
| 1 | 59 |
| 2 | 1,213 |
| 3 | 7,669 |
| 4 | 13,880 |
| 5 | 5,092 |

Average score among respondents: **3.81 / 5**.

![CSAT distribution](../data/processed/analysis_outputs/charts/q6_csat_distribution.png)

CSAT clearly degrades as resolution time grows (this relationship **is**
built into the generator and shows up as designed):

![CSAT vs resolution time](../data/processed/analysis_outputs/charts/q6_csat_vs_resolution.png)

`q6_csat_vs_factors.csv` has the full breakdown further split by
reopen count and escalation flag for deeper slicing.

---

## Q7. Cost per ticket / per resolved ticket / per SLA breach, by team & department

Cost efficiency varies substantially by team — the costliest teams run
**~INR 16,400–16,600 per ticket** (Technical Team 09, Onboarding Team 04,
both in Customer Onboarding) versus the leanest at **~INR 2,500 per
ticket** (Billing Team 08, Technical Support). The spread is large enough
to be a real headcount/staffing-mix conversation, not noise — worth cross-
checking against each team's designation mix (Manager/Team-Lead-heavy
teams carry more cost per ticket by construction, since seniority cost is
baked into `base_monthly_cost_inr`).

![Cost per resolved ticket by department](../data/processed/analysis_outputs/charts/q7_cost_per_resolved_by_department.png)

Full team-level table: `q7_cost_efficiency_by_team.csv`.

---

## Q8. Where are the data quality issues, and how much do they matter?

| Issue | Count | Rate |
|---|---:|---:|
| Missing `first_response_ts` | 4,320 | 4.00% |
| Missing `sla_policy_id` | 1,080 | 1.00% |
| Non-positive resolution duration | 541 | 0.50% |
| Invalid status/timestamp combination | 864 | 0.80% |
| Duplicate `ticket_number` | 641 | 0.60% |
| Orphaned assignment `employee_id` | 2,435 | 1.50% |

All six issues land within or near their designed rates (see
`analysis/validate_generation.py` output). None of the business-question
queries above trust these rows blindly: `sql/cleaning_views.sql` defines
`vw_ticket_clean` / `vw_ticket_analysis`, which **flag** (rather than
silently drop) bad-duration and invalid-status rows and null out their
derived `resolution_hours`, so every metric above is computed only from
rows that survive cleaning — a ~1.3% combined exclusion rate for the
duration-based metrics (Q2, Q3, Q5, Q7), which is immaterial to the
headline numbers but is exactly the kind of check a real pipeline needs to
make explicit rather than assume away.

---

## Known limitations of this synthetic model (stated plainly)
1. **Reassignment churn is not causally linked to delay** (see Q5) —
   flagged above as the top candidate fix if this generator is extended.
2. **Employee dimension is SCD-1** (current state only) — no historical
   team/designation change tracking, which a real HRMS would have.
3. **CSAT and workload imbalance** are intentionally hand-built into the
   generator (not emergent), so they demonstrate the *kind* of signal a
   real analysis would surface, but the specific effect sizes are
   generator parameters, not independently discovered facts.
