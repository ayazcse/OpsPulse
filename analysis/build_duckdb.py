"""
Build a DuckDB database from the generated CSVs, mirroring sql/schema.sql.
This gives a fully working, queryable version of OpsPulse in this sandbox
without requiring a live PostgreSQL server. The same logical schema (and
the same SQL, with trivial dialect tweaks) applies if loaded into Postgres
via sql/schema.sql + sql/load.sql.
"""
import os
import duckdb

RAW = os.path.join(os.path.dirname(__file__), "..", "data", "raw")
DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "processed", "opspulse.duckdb")

TABLES = [
    "dim_date", "dim_location", "dim_shift", "dim_priority", "dim_category",
    "dim_department", "dim_team", "dim_employee", "dim_customer", "dim_sla_policy",
    "fact_ticket", "fact_ticket_assignment_history", "fact_sla_performance",
    "fact_employee_workload", "fact_customer_satisfaction", "fact_escalation",
    "fact_operational_cost",
]


def main():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    con = duckdb.connect(DB_PATH)
    for t in TABLES:
        csv_path = os.path.join(RAW, f"{t}.csv")
        con.execute(f"CREATE TABLE {t} AS SELECT * FROM read_csv_auto('{csv_path}', sample_size=-1)")
        n = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
        print(f"  loaded {t:<32s} {n:>9,} rows")
    con.close()
    print(f"\nDuckDB database ready at {os.path.abspath(DB_PATH)}")


if __name__ == "__main__":
    main()
