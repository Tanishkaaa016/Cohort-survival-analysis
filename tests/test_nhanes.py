"""Checks NHANES cohort rules on made-up rows."""
import sqlite3
import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "nhanes"))
from build import TABLES, run_sql  # noqa: E402


class NhanesCohortRules(unittest.TestCase):
    def test_exclusions_weights_and_derived_values(self):
        ok = dict(cycle=2005, ridageyr=50, riagendr=1, ridreth1=3, dmdeduc2=4, ridexprg=None,
                  ridstatr=2, wtmec2yr=100, wtmec4yr=None, sdmvpsu=1, sdmvstra=10, diq010=1,
                  bmxbmi=30, bpxsy1=120, bpxsy2=130, bpxsy3=None, bpxsy4=None, smq020=1,
                  smq040=3, mcq160b=2, mcq160c=2, mcq160d=2, mcq160e=1, mcq160f=2,
                  lbxtc=200, lbxgh=6.0, eligstat=1, mortstat=1, permth_exm=60)
        people = {1: ok,
                  2: {**ok, "ridageyr": 19},
                  3: {**ok, "ridexprg": 1},
                  4: {**ok, "diq010": 9},
                  5: {**ok, "bmxbmi": None},
                  6: {**ok, "cycle": 1999, "wtmec4yr": 100, "diq010": 3, "ridageyr": 85},
                  7: {**ok, "eligstat": 2}}
        rows = pd.DataFrame([{"seqn": k, **v} for k, v in people.items()])
        con = sqlite3.connect(":memory:")
        for name, cols in TABLES.items():
            keep = ["seqn", "cycle"] + cols
            rows[keep].to_sql(name, con, index=False)
        rows[["seqn", "eligstat", "mortstat", "permth_exm"]].to_sql("mort", con, index=False)
        run_sql(con)
        flow = [r[0] for r in con.execute("SELECT n FROM flow ORDER BY step")]
        got = {r[0]: r[1:] for r in con.execute(
            "SELECT seqn, years, diabetes, age, sbp, prior_cvd, smoking, weight FROM cohort")}
        self.assertEqual(flow, [7, 6, 6, 5, 4, 3, 2])
        self.assertEqual(got, {1: (5.0, 1, 50, 125, 1, "former", 10.0),
                               6: (5.0, 0, 80, 125, 1, "former", 20.0)})


if __name__ == "__main__":
    unittest.main()
