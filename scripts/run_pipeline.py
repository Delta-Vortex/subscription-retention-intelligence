"""Load the CSV files into PostgreSQL and build the subscription history and reporting tables."""
import argparse
import time

import db

FILES = {"transactions": "transactions.csv", "transactions_v2": "transactions_v2.csv", "members": "members_v3.csv",
         "train": "train.csv", "train_v2": "train_v2.csv"}
SCRIPTS = ["02_clean.sql", "03_history.sql", "04_customers.sql", "05_outcomes.sql", "06_reporting.sql"]


def run(con, name: str) -> None:
    start = time.time()
    con.execute((db.ROOT / "sql" / name).read_text(encoding="utf-8"))
    print(f"sql/{name}: {time.time() - start:.0f} s", flush=True)


def load(con, folder) -> None:
    for table, name in FILES.items():
        path = folder / name
        if not path.exists():
            raise SystemExit(f"{path} is missing. See docs/refresh_guide.md.")
        with open(path, "rb") as f, con.cursor() as cur:
            with cur.copy(f"COPY staging.{table} FROM STDIN (FORMAT csv, HEADER true)") as copy:
                while block := f.read(1 << 20):
                    copy.write(block)
            print(f"{name}: {cur.rowcount:,} rows", flush=True)
    con.execute("ANALYZE staging.transactions; ANALYZE staging.transactions_v2; ANALYZE staging.members")


LABELS = {True: "SYNTHETIC DATA: invented customers, prices and behaviour. These figures are not results of KKBox or any other company.",
          False: "KKBOX DATA: for local analysis only. The competition rules do not allow this data to be shared. Do not publish."}


def build(database: str, folder, synthetic: bool = True, reporting_only: bool = False) -> None:
    db.recreate(database)
    with db.connect(database) as con:
        # An interrupted earlier run can still be working in the server and would block this one.
        con.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = current_database() AND pid <> pg_backend_pid()")
        con.execute("SET work_mem = '512MB'; SET maintenance_work_mem = '512MB'; SET max_parallel_workers_per_gather = 2")
        if reporting_only:
            con.execute("DROP SCHEMA IF EXISTS rpt CASCADE; CREATE SCHEMA rpt")
        else:
            run(con, "01_schema.sql")
            load(con, folder)
        for name in SCRIPTS[-1:] if reporting_only else SCRIPTS:
            run(con, name)
        con.execute("INSERT INTO rpt.data_source VALUES (%s, %s)", (synthetic, LABELS[synthetic]))
        quality = db.query(con, "SELECT check_name, row_count FROM rpt.data_quality ORDER BY sort_order")
        print(quality.to_string(index=False), flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    db.add_profile_argument(parser)
    parser.add_argument("--reporting-only", action="store_true", help="rebuild only the reporting tables from the existing history")
    args = parser.parse_args()
    build(db.DATABASES[args.profile], db.DATA[args.profile], args.profile == "demo", args.reporting_only)
    print("Pipeline finished")


if __name__ == "__main__":
    main()
