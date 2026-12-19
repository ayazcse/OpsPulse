# OpsPulse — Enterprise Workforce Productivity & SLA Intelligence Platform

A complete, reproducible Data Analyst portfolio project: synthetic data
generation → PostgreSQL-ready relational warehouse → data cleaning →
analysis answering 8 real business questions, for a fictional Indian IT
services/customer-support company (**VaultServe Technologies Pvt. Ltd.**).

**All data in this project is synthetic**, generated with a fixed seed
(`generators/config.py: SEED = 20261219`) for full reproducibility. No real
company, employee, or customer data is used.

## Scale delivered
- 108,000 support tickets (target: 100,000+) ✓
- 560 employees (target: 500+) ✓
- 34 operational teams (target: 30+) ✓
- 11,000 customer accounts (target: 10,000+) ✓
- ~2.05 years of activity: Dec 2024 – Dec 2026 ✓
- 6 injected data-quality issue types, each landing within ~0.1pt of its
  designed rate (validated in `analysis/validate_generation.py`)

## Project layout
```
docs/
  BRD.md                     Business Requirements Document
  ANALYSIS_SUMMARY.md        Answers to all 8 business questions, with charts
schema/
  data_dictionary.md         Full entity list: grain, columns, relationships
sql/
  schema.sql                 PostgreSQL DDL (10 dims + 7 facts, FKs, indexes)
  load.sql                   \copy-based bulk loader for a real Postgres instance
  cleaning_views.sql         Views that flag/clean the injected DQ issues
  business_questions.sql     The 13 named queries behind ANALYSIS_SUMMARY.md
generators/
  config.py                  All reference data, seed, scale constants
  generate_opspulse_data.py  Dimension generators
  generate_facts.py          Fact table generators
  generate_all.py            Driver (`--sample` for a fast ~6k-ticket test run)
data/
  raw/*.csv                  The generated dataset (17 CSVs, ~65MB)
  processed/opspulse.duckdb  Working DuckDB build of the same schema
  processed/analysis_outputs/  CSV result of every business question + charts/
analysis/
  build_duckdb.py            Loads data/raw/*.csv into a queryable DuckDB file
  run_analysis.py            Runs cleaning_views.sql + business_questions.sql,
                              writes result CSVs and PNG charts
  validate_generation.py     Scale/DQ/referential-integrity validation report
```

## How to reproduce from scratch
```bash
cd generators
python3 generate_all.py --sample   # fast validation run (~6k tickets, 3s)
python3 generate_all.py            # full scale (~108k tickets, ~48s)

cd ../analysis
python3 validate_generation.py     # confirms scale targets + DQ rates
python3 build_duckdb.py            # builds data/processed/opspulse.duckdb
python3 run_analysis.py            # writes analysis_outputs/*.csv + charts/
```

## Loading into a real PostgreSQL instance
```bash
psql -d your_db -f sql/schema.sql
psql -d your_db -v raw_path='/absolute/path/to/data/raw' -f sql/load.sql
psql -d your_db -f sql/cleaning_views.sql
psql -d your_db -f sql/business_questions.sql   # or run queries individually
```


## Deploy the dashboard for free

OpsPulse is a Streamlit app. The simplest free public hosting option is Streamlit Community Cloud:

1. Open [Streamlit Community Cloud](https://share.streamlit.io/) and sign in with GitHub.
2. Connect GitHub and authorize access to this public repository.
3. Choose **Create app** and enter:
   - Repository: `ayazcse/OpsPulse`
   - Branch: `main`
   - Main file path: `app.py`
4. In Advanced settings, select Python **3.11** if needed, then click **Deploy**.

The app uses the included `requirements.txt` and reads its synthetic CSV data from `data/raw/`. After deployment, pushes to `main` are automatically picked up by Community Cloud. See the [official deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy).

> Render deployment is currently blocked by the workspace service cap. No existing service was deleted or resumed to make room.

## Continuous integration

GitHub Actions runs Python compilation, required-data/schema checks, and a Streamlit health-endpoint smoke test on pushes and pull requests to `main`.

## Start here
1. `docs/BRD.md` — the business problem and stakeholder requests.
2. `schema/data_dictionary.md` — the full data model.
3. `docs/ANALYSIS_SUMMARY.md` — the actual findings, with charts, including
   an honest "what this dataset can't show you" section.
