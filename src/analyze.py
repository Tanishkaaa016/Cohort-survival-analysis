"""Kaplan-Meier, log-rank and Cox regression on the analysis_cohort table."""
import argparse
import sqlite3
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from lifelines import CoxPHFitter, KaplanMeierFitter
from lifelines.statistics import logrank_test, proportional_hazard_test

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results"
# name: (cohort table, attrition table, covariates, x-axis label)
DESIGNS = {
    "age50_landmark": ("landmark_cohort", "landmark_flow",
                       ["diabetes", "male", "hypertension", "prior_cvd"],
                       "Years since 50th birthday"),
    "hypertension_onset": ("analysis_cohort", "cohort_flow",
                           ["diabetes", "age", "male", "prior_cvd"],
                           "Years since hypertension diagnosis"),
}


def analyze(con, name, table, flow, covariates, xlabel):
    out = OUT / name
    out.mkdir(parents=True, exist_ok=True)
    print(f"\n=== {name} ===")
    df = pd.read_sql(f"SELECT * FROM {table}", con)
    pd.read_sql(f"SELECT * FROM {flow} ORDER BY step", con).to_csv(
        out / "cohort_flow.csv", index=False)

    groups = df.groupby("diabetes")
    stats = {"n": ("patient", "size"), "deaths": ("event", "sum"),
             "median_followup": ("years", "median")}
    stats.update({c: (c, "mean") for c in covariates if c != "diabetes"})
    summary = groups.agg(**stats)
    summary.to_csv(out / "baseline.csv")
    print(summary)
    if df.diabetes.nunique() < 2 or df.event.sum() == 0:
        raise SystemExit("Need both exposure groups and at least one death.")

    fig, ax = plt.subplots(figsize=(8, 5))
    for value, group in groups:
        label = "Diabetes" if value else "No diabetes"
        KaplanMeierFitter(label=label).fit(group.years, group.event).plot_survival_function(ax=ax)
    ax.set(xlabel=xlabel, ylabel="Survival probability")
    fig.tight_layout()
    fig.savefig(out / "kaplan_meier.png", dpi=150)

    a, b = df[df.diabetes == 1], df[df.diabetes == 0]
    p = logrank_test(a.years, b.years, a.event, b.event).p_value
    print(f"Log-rank p = {p:.4g}")

    # Drop constant columns, which cannot be estimated.
    used = [c for c in covariates if df[c].nunique() > 1]
    model = df[used + ["years", "event"]]
    epv = df.event.sum() / len(used)
    if epv < 10:
        print(f"WARNING: {epv:.1f} events per covariate (under 10); estimates are unstable.")
    cox = CoxPHFitter().fit(model, duration_col="years", event_col="event")
    cox.summary.to_csv(out / "cox.csv")
    print(cox.summary[["exp(coef)", "exp(coef) lower 95%", "exp(coef) upper 95%", "p"]])
    print(f"Concordance = {cox.concordance_index_:.3f}")

    ph = proportional_hazard_test(cox, model, time_transform="rank")
    ph.summary.to_csv(out / "ph_test.csv")
    print("Proportional-hazards test:\n", ph.summary[["test_statistic", "p"]])
    # Sensitivity check: give each level of a violating covariate its own baseline hazard.
    # Age is grouped into bands for this.
    failed = [c for c in ph.summary.index[ph.summary.p < 0.05] if c != "diabetes"]
    if failed:
        data, strata = model.copy(), list(failed)
        if "age" in failed:
            data["age_band"] = pd.cut(data.pop("age"), [0, 30, 40, 50, 60, 200], labels=False)
            strata[strata.index("age")] = "age_band"
        strat = CoxPHFitter().fit(data, duration_col="years", event_col="event", strata=strata)
        strat.summary.to_csv(out / "cox_stratified.csv")
        print(f"Stratified by {', '.join(strata)}:")
        print(strat.summary[["exp(coef)", "exp(coef) lower 95%", "exp(coef) upper 95%", "p"]])
    plt.close(fig)


def main():
    global OUT
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", default=str(ROOT / "data" / "synthea.db"))
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    OUT = Path(args.out)
    con = sqlite3.connect(args.db)
    for name, design in DESIGNS.items():
        analyze(con, name, *design)
    con.close()


if __name__ == "__main__":
    main()
