"""Connection to the local PostgreSQL server.

The password is read by PostgreSQL's own client library from the user's password file (pgpass.conf), never from here.
Two databases are used: 'demo' holds synthetic data and 'real' holds the KKBox data, which must stay on this computer.
"""
import os
from pathlib import Path

import pandas as pd

# psycopg uses the client library that is installed with PostgreSQL, so no extra binary package is needed.
for folder in sorted(Path(os.environ.get("ProgramFiles", "/none"), "PostgreSQL").glob("*/bin"), reverse=True):
    os.environ["PATH"] = f"{folder}{os.pathsep}{os.environ['PATH']}"
    break

import psycopg  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATABASES = {"demo": "retention_demo", "real": "retention_real"}
DATA = {"demo": ROOT / "data" / "demo", "real": ROOT / "data" / "raw"}
# Results from the real data go to a folder that Git ignores.
RESULTS = {"demo": ROOT / "validation" / "demo_results", "real": ROOT / "local" / "real_results"}


def connect(database: str):
    return psycopg.connect(host=os.environ.get("PGHOST", "localhost"), port=os.environ.get("PGPORT", "5432"),
                           user=os.environ.get("PGUSER", "postgres"), dbname=database, autocommit=True)


def recreate(database: str) -> None:
    with connect("postgres") as con:
        if not con.execute("SELECT 1 FROM pg_database WHERE datname = %s", (database,)).fetchone():
            con.execute(f'CREATE DATABASE "{database}" TEMPLATE template0 ENCODING \'UTF8\'')


def query(con, sql: str) -> pd.DataFrame:
    cur = con.execute(sql)
    return pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])


def add_profile_argument(parser) -> None:
    parser.add_argument("--profile", choices=DATABASES, default="demo",
                        help="demo = synthetic data (default), real = KKBox data")
