"""Checks the influence values and the design variance."""
import sys
import unittest
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from lifelines import CoxPHFitter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "nhanes"))
from survey_cox import design_covariance, influence  # noqa: E402


def fit(data, strata):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return CoxPHFitter().fit(data, "years", "event", weights_col="w", robust=True,
                                 strata=strata, fit_options={"precision": 1e-12})


class SurveyCox(unittest.TestCase):
    def test_influence_matches_refitting(self):
        rng = np.random.default_rng(3)
        n = 80
        data = pd.DataFrame({"x": rng.integers(0, 2, n), "z": rng.normal(50, 10, n),
                             "w": rng.uniform(0.3, 3, n), "g": rng.integers(0, 2, n),
                             "years": rng.integers(1, 12, n).astype(float),  # many ties
                             "event": rng.integers(0, 2, n)})
        for strata in (None, ["g"]):
            cols = data if strata else data.drop(columns="g")
            base = fit(cols, strata)
            got = influence(base, cols, ["x", "z"], strata=strata)
            for i in range(0, n, 7):
                h = 1e-4
                up, down = cols.copy(), cols.copy()
                up.loc[i, "w"] *= 1 + h
                down.loc[i, "w"] *= 1 - h
                numeric = (fit(up, strata).params_ - fit(down, strata).params_) / (2 * h)
                np.testing.assert_allclose(got.loc[i].values, numeric[["x", "z"]].values,
                                           rtol=1e-3, atol=1e-7)

    def test_design_variance_by_hand(self):
        infl = pd.DataFrame({"x": [1.0, 2.0, 5.0]})
        design = pd.DataFrame({"stratum": [1, 1, 2, 2], "psu": [1, 2, 1, 2]})
        cov = design_covariance(infl, pd.Series([1, 1, 2]), pd.Series([1, 2, 1]), design)
        # n/(n-1) = 2. Stratum 1 totals 1, 2 give 2 x 0.5; stratum 2 totals 5, 0 give 2 x 12.5
        self.assertAlmostEqual(cov.loc["x", "x"], 26.0)


if __name__ == "__main__":
    unittest.main()
