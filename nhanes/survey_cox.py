"""Per-person influence on a weighted Cox model (Efron ties), and design-based variance.

The influence values are the building block of Taylor-linearized standard errors.
tests/test_survey_cox.py checks them against refitting with nudged weights.
"""
import numpy as np
import pandas as pd


def _score_residuals(x, time, event, weight, risk):
    order = np.argsort(time, kind="stable")
    x, time, event, weight, risk = (a[order] for a in (x, time, event, weight, risk))
    n, p = x.shape
    wr = weight * risk
    # Risk-set totals: everyone with time >= t.
    s0 = np.cumsum(wr[::-1])[::-1]
    s1 = np.cumsum((wr[:, None] * x)[::-1], axis=0)[::-1]

    resid = np.zeros((n, p))
    a, b = 0.0, np.zeros(p)  # running sums over event times
    times, starts = np.unique(time, return_index=True)
    for start, end in zip(starts, list(starts[1:]) + [n]):
        dead = start + np.flatnonzero(event[start:end])
        d = len(dead)
        if d:
            d0 = wr[dead].sum()
            d1 = (wr[dead][:, None] * x[dead]).sum(axis=0)
            mean_w = weight[dead].sum() / d
            frac = np.arange(d) / d
            denom = s0[start] - frac * d0
            xbar = (s1[start] - frac[:, None] * d1) / denom[:, None]
            step = mean_w / denom
            a += step.sum()
            b += step @ xbar
            resid[dead] += x[dead] - xbar.mean(axis=0)
            # Efron: those dying at t are only partly in the later tied risk sets.
            a_tied = (frac * step).sum()
            b_tied = (frac * step) @ xbar
            resid[dead] += risk[dead][:, None] * (x[dead] * a_tied - b_tied)
        resid[start:end] -= risk[start:end][:, None] * (x[start:end] * a - b)
    out = np.empty_like(resid)
    out[order] = resid
    return out


def influence(cox, data, covariates, time="years", event="event", weight="w", strata=None):
    """Change in each coefficient per unit relative change in one person's weight."""
    x = data[covariates].to_numpy(float)
    x = x - x.mean(axis=0)
    beta = cox.params_[covariates].to_numpy()
    risk = np.exp(x @ beta)
    w = data[weight].to_numpy(float)
    t, e = data[time].to_numpy(float), data[event].to_numpy(bool)
    resid = np.zeros_like(x)
    groups = data.groupby(strata).indices.values() if strata else [np.arange(len(data))]
    for idx in groups:
        resid[idx] = _score_residuals(x[idx], t[idx], e[idx], w[idx], risk[idx])
    cov = cox.variance_matrix_.loc[covariates, covariates].to_numpy()
    return pd.DataFrame((w[:, None] * resid) @ cov, index=data.index, columns=covariates)


def design_covariance(infl, stratum, psu, design):
    """Covariance for a stratified, clustered sample.

    design lists every (stratum, psu) in the full survey, so that clusters with no
    one in the analysed subgroup still count.
    """
    totals = infl.groupby([stratum, psu]).sum()
    totals.index.names = ["stratum", "psu"]
    totals = totals.reindex(pd.MultiIndex.from_frame(design[["stratum", "psu"]]), fill_value=0.0)
    cov = np.zeros((infl.shape[1],) * 2)
    for _, group in totals.groupby(level="stratum"):
        n = len(group)
        if n > 1:
            centred = group.values - group.values.mean(axis=0)
            cov += n / (n - 1) * centred.T @ centred
    return pd.DataFrame(cov, index=infl.columns, columns=infl.columns)
