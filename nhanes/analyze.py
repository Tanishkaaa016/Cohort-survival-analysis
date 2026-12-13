"""Survey-weighted Kaplan-Meier and Cox regression on the NHANES cohort."""
import sqlite3
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from lifelines import CoxPHFitter, KaplanMeierFitter
from scipy.stats import t as student_t

from survey_cox import design_covariance, influence

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "nhanes"

DEMOGRAPHIC = ["age", "male", "race_1", "race_2", "race_4", "race_5"]  # ref: non-Hispanic White
CLINICAL = ["edu_1", "edu_2", "edu_3", "edu_4", "smoke_former", "smoke_current",
            "bmi", "sbp", "cholesterol", "prior_cvd"]  # refs: college graduate, never smoked
MODELS = {"unadjusted": [], "demographics": DEMOGRAPHIC, "full": DEMOGRAPHIC + CLINICAL}


def add_dummies(df):
    for code in (1, 2, 4, 5):
        df[f"race_{code}"] = (df.race == code).astype(int)
    for code in (1, 2, 3, 4):
        df[f"edu_{code}"] = (df.education == code).astype(int)
    for level in ("former", "current"):
        df[f"smoke_{level}"] = (df.smoking == level).astype(int)
    return df


def fit_cox(df, covariates, design, strata=None):
    cols = ["diabetes"] + covariates
    data = df[cols + ["years", "event"] + (strata or [])].copy()
    data["w"] = df.weight / df.weight.mean()
    cox = CoxPHFitter().fit(data, "years", "event", weights_col="w", robust=True, strata=strata)
    infl = influence(cox, data, list(cox.params_.index), strata=strata)
    cov = design_covariance(infl, df.stratum, df.psu, design)
    se = pd.Series(np.sqrt(np.diag(cov)), index=cov.index)
    dof = len(design) - design.stratum.nunique()
    crit = student_t.ppf(0.975, dof)
    table = pd.DataFrame({
        "hr": np.exp(cox.params_),
        "lower_95": np.exp(cox.params_ - crit * se),
        "upper_95": np.exp(cox.params_ + crit * se),
        "p": 2 * student_t.sf(np.abs(cox.params_ / se), dof),
    })
    return cox, data, table


def main():
    warnings.filterwarnings("ignore", message=".*weights are not integers.*")
    OUT.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(ROOT / "data" / "nhanes.db")
    df = add_dummies(pd.read_sql("SELECT * FROM cohort", con))
    design = pd.read_sql(
        "SELECT DISTINCT stratum, psu FROM base WHERE ridstatr = 2 AND weight > 0", con)
    pd.read_sql("SELECT * FROM flow ORDER BY step", con).to_csv(OUT / "cohort_flow.csv", index=False)
    con.close()

    rows = {}
    for value, g in df.groupby("diabetes"):
        mean = lambda col: np.average(g[col], weights=g.weight)
        rows["diabetes" if value else "no_diabetes"] = {
            "n": len(g), "deaths": int(g.event.sum()), "age": mean("age"), "male": mean("male"),
            "bmi": mean("bmi"), "sbp": mean("sbp"), "prior_cvd": mean("prior_cvd"),
            "current_smoker": mean("smoke_current")}
    baseline = pd.DataFrame(rows)
    baseline.to_csv(OUT / "baseline_weighted.csv")
    print(baseline.round(3))

    fig, ax = plt.subplots(figsize=(8, 5))
    for value, g in df.groupby("diabetes"):
        km = KaplanMeierFitter(label="Diabetes" if value else "No diabetes")
        km.fit(g.years, g.event, weights=g.weight / g.weight.mean())
        km.plot_survival_function(ax=ax, ci_show=False)
    ax.set(xlabel="Years since examination", ylabel="Weighted survival probability",
           title="NHANES 1999-2018, unadjusted")
    fig.tight_layout()
    fig.savefig(OUT / "kaplan_meier.png", dpi=150)
    plt.close(fig)

    results, fits = [], {}
    for name, covariates in MODELS.items():
        fits[name] = fit_cox(df, covariates, design)
        results.append(fits[name][2].loc["diabetes"].rename(name))

    cox, data, full = fits["full"]
    full.to_csv(OUT / "cox_full.csv")
    # Sensitivity 1: also count HbA1c of 6.5% or higher as diabetes.
    lab = df[df.hba1c.notna()].copy()
    lab["diabetes"] = ((lab.diabetes == 1) | (lab.hba1c >= 6.5)).astype(int)
    results.append(fit_cox(lab, MODELS["full"], design)[2].loc["diabetes"].rename("full_with_hba1c"))

    # Sensitivity 2: separate baseline hazards where proportional hazards is in doubt.
    banded = df.assign(age_band=pd.cut(df.age, [0, 40, 50, 60, 70, 79, 80], labels=False))
    rest = [c for c in MODELS["full"] if c not in ("age", "male")]
    results.append(fit_cox(banded, rest, design, strata=["age_band", "male"])[2]
                   .loc["diabetes"].rename("full_stratified_age_sex"))

    # Proportional-hazards check: the diabetes hazard ratio within follow-up periods.
    for start, end in ((0, 5), (5, 10), (10, 25)):
        part = df[df.years > start].copy()
        part["event"] = ((part.event == 1) & (part.years <= end)).astype(int)
        part["years"] = part.years.clip(upper=end) - start
        name = f"full_years_{start}_to_{end}"
        results.append(fit_cox(part, MODELS["full"], design)[2].loc["diabetes"].rename(name))

    summary = pd.DataFrame(results)
    summary.to_csv(OUT / "diabetes_hazard_ratios.csv")
    print(summary)
    print(full)


if __name__ == "__main__":
    main()
