"""Load Synthea CSVs into SQLite and build both cohorts."""
import argparse
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLES = ("patients", "conditions", "encounters")


def build(data_dir, db_path):
    con = sqlite3.connect(db_path)
    for name in TABLES:
        df = pd.read_csv(Path(data_dir) / f"{name}.csv", dtype=str)
        df.columns = df.columns.str.lower()
        df.to_sql(name, con, if_exists="replace", index=False)
    con.executescript(
        "CREATE INDEX ix_cond ON conditions(patient, code);"
        "CREATE INDEX ix_enc ON encounters(patient);"
    )
    for script in ("cohort.sql", "landmark.sql"):
        con.executescript((ROOT / "sql" / script).read_text())
    con.commit()
    return con


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("data_dir", help="folder holding the Synthea CSV files")
    ap.add_argument("--db", default=str(ROOT / "data" / "synthea.db"))
    args = ap.parse_args()
    con = build(args.data_dir, args.db)
    for table in ("cohort_flow", "landmark_flow"):
        print(f"\n{table}")
        print(pd.read_sql(f"SELECT * FROM {table} ORDER BY step", con).to_string(index=False))
