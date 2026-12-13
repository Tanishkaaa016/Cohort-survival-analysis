"""Checks cohort rules on hand-made patients with known answers."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from build_cohort import build  # noqa: E402

HTN, DM = "59621000", "44054006"


class CohortRules(unittest.TestCase):
    def test_inclusion_outcomes_and_covariates(self):
        # id: birthdate, death, sex, first encounter, last encounter
        people = {
            "alive": ("1960-01-01", "", "M", "2000-01-01", "2020-01-01"),
            "died": ("1950-01-01", "2015-01-01", "F", "2000-01-01", "2015-01-01"),
            "child": ("2000-01-01", "", "F", "2001-01-01", "2020-01-01"),
            "new": ("1960-01-01", "", "M", "2009-12-01", "2020-01-01"),
            "nofollow": ("1960-01-01", "", "M", "2000-01-01", "2010-01-01"),
        }
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "patients.csv").write_text("Id,BIRTHDATE,DEATHDATE,GENDER\n" + "".join(
                f"{k},{v[0]},{v[1]},{v[2]}\n" for k, v in people.items()))
            (d / "encounters.csv").write_text("Id,START,PATIENT\n" + "".join(
                f"{k}{i},{v[i]}T00:00:00Z,{k}\n" for k, v in people.items() for i in (3, 4)))
            (d / "conditions.csv").write_text(
                "START,PATIENT,CODE\n"
                + "".join(f"2010-01-01,{k},{HTN}\n" for k in people)
                + f"2005-01-01,alive,{DM}\n"
                + f"2012-01-01,died,{DM}\n")  # after index: must not count
            con = build(d, d / "t.db")
            flow = [r[0] for r in con.execute("SELECT n FROM cohort_flow ORDER BY step")]
            rows = {r[0]: r[1:] for r in con.execute(
                "SELECT patient, event, diabetes, ROUND(years) FROM analysis_cohort")}
            landmark = {r[0]: r[1:] for r in con.execute(
                "SELECT patient, event, diabetes, hypertension, ROUND(years) FROM landmark_cohort")}
            con.close()
        # "died" turns 50 in 2000, the same day as their first encounter: no prior history.
        # "child" never reaches 50 in the data. "nofollow" is last seen before turning 50.
        self.assertEqual(landmark, {"alive": (0, 1, 1, 10.0)})
        self.assertEqual(flow, [5, 4, 3, 2])
        self.assertEqual(rows, {"alive": (0, 1, 10.0), "died": (1, 0, 5.0)})


if __name__ == "__main__":
    unittest.main()
