"""Load the downloaded NHANES files into SQLite and run cohort.sql."""
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "nhanes"
DB = ROOT / "data" / "nhanes.db"
CYCLES = range(1999, 2018, 2)

# table: columns kept. Columns absent in a cycle are filled with NULL.
TABLES = {
    "demo": ["ridageyr", "riagendr", "ridreth1", "dmdeduc2", "ridexprg", "ridstatr",
             "wtmec2yr", "wtmec4yr", "sdmvpsu", "sdmvstra"],
    "diq": ["diq010"],
    "bmx": ["bmxbmi"],
    "bpx": ["bpxsy1", "bpxsy2", "bpxsy3", "bpxsy4"],
    "smq": ["smq020", "smq040"],
    "mcq": ["mcq160b", "mcq160c", "mcq160d", "mcq160e", "mcq160f"],
    "tchol": ["lbxtc"],
    "ghb": ["lbxgh"],
}


def read_survey(table, columns):
    frames = []
    for year in CYCLES:
        df = pd.read_sas(DATA / f"{year}_{table.upper()}.xpt", format="xport")
        df.columns = df.columns.str.lower()
        df = df.reindex(columns=["seqn"] + columns)
        df = df.mask(df.abs() < 1e-60, 0.0)  # SAS zeros can read as tiny numbers
        frames.append(df.assign(cycle=year))
    return pd.concat(frames, ignore_index=True)


def read_mortality():
    """Fixed-width layout of the public-use linked mortality files."""
    frames = [pd.read_fwf(DATA / f"{year}_MORT.dat", header=None, na_values=".",
                          colspecs=[(0, 6), (14, 15), (15, 16), (45, 48)],
                          names=["seqn", "eligstat", "mortstat", "permth_exm"])
              for year in CYCLES]
    return pd.concat(frames, ignore_index=True)


def run_sql(con):
    con.executescript((ROOT / "nhanes" / "cohort.sql").read_text())
    con.commit()


def main():
    con = sqlite3.connect(DB)
    tables = {name: read_survey(name, cols) for name, cols in TABLES.items()}
    tables["mort"] = read_mortality()
    for name, df in tables.items():
        if df.seqn.duplicated().any():
            raise ValueError(f"{name}: more than one row per person")
        df.to_sql(name, con, if_exists="replace", index=False)
        con.execute(f"CREATE UNIQUE INDEX ix_{name} ON {name}(seqn)")
    run_sql(con)
    print(pd.read_sql("SELECT * FROM flow ORDER BY step", con).to_string(index=False))
    con.close()


if __name__ == "__main__":
    main()
