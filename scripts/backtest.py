"""Rolling-origin backtest of quarterly price/m2 growth forecasts.

Target: cumulative log growth over h = 1, 2, 4 quarters (in %), for the city average and the six
central districts, nominal and deflated by UB CPI. At origin t the models see prices and macro data
up to and including quarter t; publication lags are ignored.

Models:
  naive        no change
  drift        mean quarterly growth up to t, times h
  persist4     growth over the last four quarters, scaled to h
  ols, ridge   direct h-step regression on own lags and lagged macro
  ar1, arx1    AR(1) on quarterly growth, without and with macro (city average only)
  blend        w * persist4 + (1 - w) * drift, w picked from past forecast errors only

Writes results/backtest_forecasts.csv, backtest_metrics.csv and backtest_ub.png.
"""

from __future__ import annotations

import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression, RidgeCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from statsmodels.tsa.statespace.sarimax import SARIMAX

from common import choose_weight, to_quarter_index
from config import (
    MACRO_FEATURES,
    NEW_REGIME_START,
    PROCESSED,
    QUARTERLY_BACKTEST_START,
    QUARTERLY_HORIZONS,
    RESULTS,
    UB,
)


def load() -> tuple[dict[str, pd.DataFrame], pd.DataFrame]:
    panel = pd.read_csv(PROCESSED / "ub_price_quarterly.csv")
    macro = pd.read_csv(PROCESSED / "macro_quarterly.csv")
    macro.index = to_quarter_index(macro["period"])
    lp = {}
    for kind, col in [("nominal", "log_price"), ("real", "log_price_real")]:
        w = panel.pivot(index="period", columns="district", values=col)
        w.index = to_quarter_index(w.index)
        lp[kind] = w.sort_index() * 100  # differences are then in %
    return lp, macro[MACRO_FEATURES]


def features(y: pd.Series, macro: pd.DataFrame) -> pd.DataFrame:
    g1 = y.diff()
    return pd.DataFrame({"g1": g1, "g1_l1": g1.shift(1), "g4": y.diff(4)}).join(macro, how="left")


def ar1_forecast(g1: pd.Series, h: int, exog: pd.DataFrame | None = None) -> float:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        if exog is None:
            res = SARIMAX(g1, order=(1, 0, 0), trend="c").fit(disp=False)
            return float(res.forecast(h).sum())
        d = pd.concat([g1.rename("y"), exog.shift(1)], axis=1).dropna()  # macro at t-1 explains growth at t
        res = SARIMAX(d["y"], exog=d[exog.columns], order=(1, 0, 0), trend="c").fit(disp=False)
        future = pd.DataFrame([exog.iloc[-1].values] * h, columns=exog.columns)  # held at the last value
        return float(res.forecast(h, exog=future).sum())


def run_series(y: pd.Series, macro: pd.DataFrame, district: str, kind: str) -> list[dict]:
    y = y.dropna()
    g1 = y.diff().dropna()
    X = features(y, macro)
    origins = [t for t in y.index if t >= pd.Period(QUARTERLY_BACKTEST_START, "Q")]
    out = []
    for h in QUARTERLY_HORIZONS:
        target = y.shift(-h) - y
        train_all = X.join(target.rename("tgt"))
        for t in origins:
            if t + h > y.index.max():
                break
            hist = g1[g1.index <= t]
            fc = {"naive": 0.0, "drift": hist.mean() * h, "persist4": (y[t] - y[t - 4]) * h / 4}

            train = train_all[train_all.index <= t - h].dropna()
            xt = X.loc[[t]]
            if len(train) >= 12 and not xt.isna().any(axis=None):
                fc["ols"] = float(LinearRegression().fit(train[X.columns], train["tgt"]).predict(xt)[0])
                ridge = make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-2, 3, 30)))
                fc["ridge"] = float(ridge.fit(train[X.columns], train["tgt"]).predict(xt)[0])
            if district == UB:
                gh = hist[hist.index >= pd.Period("2008Q1", "Q")]
                exog = macro.loc[(macro.index >= gh.index.min() - 1) & (macro.index <= t)]
                fc["ar1"] = ar1_forecast(gh, h)
                fc["arx1"] = ar1_forecast(gh, h, exog)

            for model, f in fc.items():
                out.append(
                    {
                        "kind": kind,
                        "district": district,
                        "h": h,
                        "origin": str(t),
                        "model": model,
                        "forecast": f,
                        "actual": target[t],
                    }
                )
    return out


def add_blend(
    fc: pd.DataFrame, fast: str = "persist4", slow: str = "drift", step: int = 1, freq: str = "Q"
) -> pd.DataFrame:
    """Append model='blend' rows: w * fast + (1 - w) * slow.

    At origin t, w is fitted only on earlier forecasts whose target date (origin + h * step) is
    already observed at t, so there is no look-ahead.
    """
    rows = []
    for (kind, d, h), g in fc.groupby(["kind", "district", "h"]):
        wide = g.pivot(index="origin", columns="model", values="forecast")
        wide["actual"] = g.groupby("origin")["actual"].first()
        wide = wide.dropna(subset=[fast, slow])
        per = pd.PeriodIndex(wide.index, freq=freq)
        for i, (origin, r) in enumerate(wide.iterrows()):
            w = choose_weight(wide[(per + h * step) <= per[i]], fast, slow)
            rows.append(
                {
                    "kind": kind,
                    "district": d,
                    "h": h,
                    "origin": origin,
                    "model": "blend",
                    "forecast": w * r[fast] + (1 - w) * r[slow],
                    "actual": r["actual"],
                    "w": w,
                }
            )
    return pd.concat([fc, pd.DataFrame(rows)], ignore_index=True)


def metrics(fc: pd.DataFrame) -> pd.DataFrame:
    """Error metrics per series and horizon, on the origins where every model has a forecast."""
    fc = fc.assign(err=fc["forecast"] - fc["actual"])
    rows = []
    for sample, sub in [("all", fc), ("2022+", fc[fc["origin"] >= NEW_REGIME_START])]:
        for (kind, d, h), g in sub.groupby(["kind", "district", "h"]):
            n_models = g.groupby("origin")["model"].nunique()
            g = g[g["origin"].isin(n_models[n_models == n_models.max()].index)]
            res = {}
            for m, gm in g.groupby("model"):
                nz = gm[gm["actual"] != 0]
                hit = np.nan if m == "naive" else float((np.sign(nz["forecast"]) == np.sign(nz["actual"])).mean())
                res[m] = {
                    "kind": kind,
                    "district": d,
                    "h": h,
                    "sample": sample,
                    "model": m,
                    "n": len(gm),
                    "mae": gm["err"].abs().mean(),
                    "rmse": np.sqrt((gm["err"] ** 2).mean()),
                    "hit_rate": hit,
                    "mean_actual": gm["actual"].mean(),
                }
            for m in res:
                res[m]["rmse_rel_naive"] = res[m]["rmse"] / res["naive"]["rmse"]
                res[m]["rmse_rel_drift"] = res[m]["rmse"] / res["drift"]["rmse"]
                rows.append(res[m])
    return pd.DataFrame(rows)


def plot(fc: pd.DataFrame, met: pd.DataFrame) -> None:
    sub = met[(met.kind == "nominal") & (met.district == UB) & (met["sample"] == "all")]
    fig, axes = plt.subplots(len(QUARTERLY_HORIZONS), 1, figsize=(10, 9), sharex=True)
    for ax, h in zip(axes, QUARTERLY_HORIZONS, strict=True):
        best = sub[(sub.h == h) & (sub.model != "naive")].sort_values("rmse").iloc[0]["model"]
        d = fc[(fc.kind == "nominal") & (fc.district == UB) & (fc.h == h)]
        piv = d.pivot(index="origin", columns="model", values="forecast")
        act = d.groupby("origin")["actual"].first()
        x = [(pd.Period(o, "Q") + h).to_timestamp() for o in act.index]  # target quarter
        ax.plot(x, act.values, color="#222", lw=2, label="actual")
        ax.plot(x, piv[best].values, color="#1f6feb", lw=1.6, label=f"best: {best}")
        ax.plot(x, piv["drift"].values, color="#d29922", lw=1.2, ls="--", label="drift")
        ax.axhline(0, color="#888", lw=1, label="naive (0)")
        ax.axvline(pd.Period(NEW_REGIME_START, "Q").to_timestamp(), color="#c00", lw=0.8, ls=":")
        ax.set_ylabel(f"{h}q log growth, %")
        ax.set_title(f"UB average, nominal price/m², h={h} quarter(s)", fontsize=10, loc="left")
        ax.legend(fontsize=8, ncol=4, loc="upper left")
        ax.grid(alpha=0.3)
    axes[-1].set_xlabel("target quarter (dotted line: new NSO method from 2022Q1)")
    fig.tight_layout()
    fig.savefig(RESULTS / "backtest_ub.png", dpi=150)
    plt.close(fig)


def main() -> None:
    lp, macro = load()
    rows = []
    for kind in ["nominal", "real"]:
        for d in lp[kind].columns:
            rows += run_series(lp[kind][d], macro, d, kind)
    fc = add_blend(pd.DataFrame(rows))
    met = metrics(fc)
    RESULTS.mkdir(exist_ok=True)
    fc.to_csv(RESULTS / "backtest_forecasts.csv", index=False)
    met.round(4).to_csv(RESULTS / "backtest_metrics.csv", index=False)
    plot(fc, met)

    ub = met[(met.kind == "nominal") & (met.district == UB) & (met["sample"] == "all")]
    table = ub.pivot(index="model", columns="h", values="rmse_rel_naive")
    print("UB average, nominal, all origins: RMSE relative to the no-change forecast")
    print(table.sort_values(QUARTERLY_HORIZONS[-1]).round(2).to_string())


if __name__ == "__main__":
    main()
