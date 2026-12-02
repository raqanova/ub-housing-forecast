"""Forecast the NSO housing price index (monthly) and district price/m2 (quarterly).

Main target: NSO housing price index for Ulaanbaatar, chained so that 2023-01 = 1.0, at 1, 3, 6
and 12 months. Models, all on log growth:
  naive          no change
  longrun_prior  mean growth of the old quarterly price/m2 series 2008-2021, per month
  drift_local    mean monthly growth of the index since 2022
  persist12      growth over the last 12 months, scaled to h
  ar1            AR(1) on monthly index growth since 2022
  blend          w * persist12 + (1 - w) * longrun_prior, w picked from past errors only

The blend is the headline model because it did best in the longer quarterly backtest; the index
backtest (origins from 2023-01) is reported next to it. Intervals are the point forecast plus
empirical quantiles of the model's own out-of-sample errors at that horizon.

Secondary target: district average price/m2, 1-4 quarters ahead, using the blend from
backtest.py with intervals from its 2022+ errors (run backtest.py first).

Writes results/forecast_latest.csv, index_backtest_metrics.csv, index_backtest_forecasts.csv
and forecast_ub.png.
"""

from __future__ import annotations

import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX

from common import choose_weight, long_run_growth_monthly, read_raw, to_quarter_index
from config import MONTHLY_BACKTEST_START, MONTHLY_HORIZONS, NEW_REGIME_START, PROCESSED, RESULTS, UB

QUARTER_HORIZONS = [1, 2, 3, 4]
INTERVALS = {"80": (0.10, 0.90), "90": (0.05, 0.95)}


def load_index() -> pd.Series:
    m = pd.read_csv(PROCESSED / "ub_monthly.csv")
    s = m.set_index(pd.PeriodIndex(m["period"], freq="M"))["price_index_chained"].dropna()
    return np.log(s) * 100


def ar1_forecast(g: pd.Series, h: int) -> float:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = SARIMAX(g.values, order=(1, 0, 0), trend="c").fit(disp=False)
    return float(res.forecast(h).sum())


def point_forecasts(y: pd.Series, t: pd.Period, h: int, prior: float) -> dict[str, float]:
    yt = y[y.index <= t]
    g = yt.diff().dropna()
    return {
        "naive": 0.0,
        "longrun_prior": prior * h,
        "drift_local": g.mean() * h,
        "persist12": (yt[t] - yt[t - 12]) * h / 12,
        "ar1": ar1_forecast(g, h),
    }


def wide_forecasts(bt: pd.DataFrame) -> pd.DataFrame:
    wide = bt.pivot(index="origin", columns="model", values="forecast")
    wide["actual"] = bt.groupby("origin")["actual"].first()
    return wide


def index_backtest(y: pd.Series, prior: float) -> pd.DataFrame:
    start = pd.Period(MONTHLY_BACKTEST_START, "M")
    rows = []
    for h in MONTHLY_HORIZONS:
        for t in y.index:
            if t < start or t + h > y.index.max():
                continue
            actual = y[t + h] - y[t]
            for model, f in point_forecasts(y, t, h, prior).items():
                rows.append({"h": h, "origin": t, "model": model, "forecast": f, "actual": actual})
    bt = pd.DataFrame(rows)

    blend = []
    for h, g in bt.groupby("h"):
        wide = wide_forecasts(g)
        for origin, r in wide.iterrows():
            w = choose_weight(wide[wide.index + h <= origin], "persist12", "longrun_prior", min_obs=6)
            blend.append(
                {
                    "h": h,
                    "origin": origin,
                    "model": "blend",
                    "w": w,
                    "actual": r["actual"],
                    "forecast": w * r["persist12"] + (1 - w) * r["longrun_prior"],
                }
            )
    bt = pd.concat([bt, pd.DataFrame(blend)], ignore_index=True)
    bt["err"] = bt["actual"] - bt["forecast"]
    return bt


def index_metrics(bt: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (h, m), g in bt.groupby(["h", "model"]):
        nz = g[g["actual"] != 0]
        rows.append(
            {
                "h_months": h,
                "model": m,
                "n": len(g),
                "mae": g["err"].abs().mean(),
                "rmse": np.sqrt((g["err"] ** 2).mean()),
                "hit_rate": np.nan if m == "naive" else (np.sign(nz["forecast"]) == np.sign(nz["actual"])).mean(),
            }
        )
    met = pd.DataFrame(rows)
    for ref, col in [("naive", "rmse_rel_naive"), ("longrun_prior", "rmse_rel_longrun")]:
        base = met[met.model == ref].set_index("h_months")["rmse"]
        met[col] = met["rmse"] / met["h_months"].map(base)
    return met.sort_values(["h_months", "rmse"])


def index_forecast(y: pd.Series, bt: pd.DataFrame, prior: float) -> pd.DataFrame:
    T = y.index.max()
    rows = []
    for h in MONTHLY_HORIZONS:
        pf = point_forecasts(y, T, h, prior)
        g = bt[bt.h == h]
        w = choose_weight(wide_forecasts(g), "persist12", "longrun_prior", min_obs=6)
        pf["blend"] = w * pf["persist12"] + (1 - w) * pf["longrun_prior"]
        for model, f in pf.items():
            e = g[g.model == model]["err"]
            r = {
                "series": "price_index_UB (2023-01=1)",
                "freq": "M",
                "origin": str(T),
                "h": h,
                "target_period": str(T + h),
                "model": model,
                "headline": model == "blend",
                "w_persist": w if model == "blend" else np.nan,
                "growth_pct": np.expm1(f / 100) * 100,
                "level": np.exp((y[T] + f) / 100),
                "last_level": np.exp(y[T] / 100),
                "n_backtest_errors": len(e),
            }
            for tag, (ql, qh) in INTERVALS.items():
                lo, hi = f + e.quantile(ql), f + e.quantile(qh)
                r[f"growth_lo{tag}"] = np.expm1(lo / 100) * 100
                r[f"growth_hi{tag}"] = np.expm1(hi / 100) * 100
                r[f"level_lo{tag}"] = np.exp((y[T] + lo) / 100)
                r[f"level_hi{tag}"] = np.exp((y[T] + hi) / 100)
            rows.append(r)
    return pd.DataFrame(rows)


def blend_errors(bt: pd.DataFrame, district: str, h: int) -> pd.Series:
    b = bt[(bt.district == district) & (bt.h == h) & (bt.model == "blend") & (bt.origin >= NEW_REGIME_START)]
    return b.actual - b.forecast


def district_forecast() -> pd.DataFrame:
    p = pd.read_csv(PROCESSED / "ub_price_quarterly.csv")
    bt = pd.read_csv(RESULTS / "backtest_forecasts.csv")
    bt = bt[bt.kind == "nominal"]
    rows = []
    for d, g in p.groupby("district"):
        lp = g.set_index(to_quarter_index(g["period"])).sort_index()["log_price"] * 100
        T = lp.index.max()
        drift = lp.diff().mean()
        for h in QUARTER_HORIZONS:
            # h=3 was not backtested: use the h=4 weight and an interpolated error spread
            b = bt[(bt.district == d) & (bt.h == (4 if h == 3 else h))]
            w = choose_weight(wide_forecasts(b).dropna(subset=["persist4", "drift"]), "persist4", "drift")
            f = w * (lp[T] - lp[T - 4]) * h / 4 + (1 - w) * drift * h
            if h == 3:
                e = pd.concat([blend_errors(bt, d, 2) * 1.5, blend_errors(bt, d, 4) * 0.75])
            else:
                e = blend_errors(bt, d, h)
            lo, hi = f + e.quantile(0.10), f + e.quantile(0.90)
            rows.append(
                {
                    "series": f"avg_price_m2_{d} (thousand MNT)",
                    "freq": "Q",
                    "origin": str(T),
                    "h": h,
                    "target_period": str(T + h),
                    "model": "blend",
                    "headline": True,
                    "w_persist": w,
                    "growth_pct": np.expm1(f / 100) * 100,
                    "level": np.exp((lp[T] + f) / 100),
                    "last_level": np.exp(lp[T] / 100),
                    "n_backtest_errors": len(e),
                    "growth_lo80": np.expm1(lo / 100) * 100,
                    "growth_hi80": np.expm1(hi / 100) * 100,
                    "level_lo80": np.exp((lp[T] + lo) / 100),
                    "level_hi80": np.exp((lp[T] + hi) / 100),
                }
            )
    return pd.DataFrame(rows)


def plot(y: pd.Series, fc_idx: pd.DataFrame, fc_d: pd.DataFrame) -> None:
    fig, axes = plt.subplots(3, 1, figsize=(10, 12))

    ax = axes[0]
    lvl = np.exp(y / 100)
    ax.plot(lvl.index.to_timestamp(), lvl.values, color="#222", lw=2, label="NSO housing price index (chained)")
    T = y.index.max()
    b = fc_idx[fc_idx.model == "blend"].sort_values("h")
    xs = [T.to_timestamp()] + [pd.Period(p, "M").to_timestamp() for p in b.target_period]
    last = np.exp(y[T] / 100)
    for tag, alpha in [("90", 0.15), ("80", 0.3)]:
        ax.fill_between(
            xs,
            [last] + list(b[f"level_lo{tag}"]),
            [last] + list(b[f"level_hi{tag}"]),
            color="#1f6feb",
            alpha=alpha,
            lw=0,
            label=f"{tag}% interval (from backtest errors)",
        )
    ax.plot(xs, [last] + list(b["level"]), color="#1f6feb", lw=2, marker="o", ms=4, label="blend forecast")
    for model, c in [("persist12", "#d29922"), ("longrun_prior", "#8250df"), ("ar1", "#2da44e")]:
        s = fc_idx[fc_idx.model == model].sort_values("h")
        ax.plot(xs, [last] + list(s["level"]), color=c, lw=1, ls="--", label=model)
    ax.set_title("UB housing price index (NSO, 2023-01 = 1.0): history and forecast", loc="left", fontsize=10)
    ax.legend(fontsize=7, loc="upper left")
    ax.grid(alpha=0.3)

    ax = axes[1]
    chg = read_raw("housing_price_change")
    for grp, c, label in [
        ("new", "#1f6feb", "new flats"),
        ("old", "#d29922", "existing flats"),
        ("total", "#222", "total"),
    ]:
        s = chg[chg.Groups.str.contains(grp)].pivot_table(index="period", columns="Indicator", values="value")
        s = s.iloc[:, 0].combine_first(s.iloc[:, 1]) if s.shape[1] > 1 else s.iloc[:, 0]
        s.index = pd.PeriodIndex(s.index, freq="M").to_timestamp()
        ax.plot(s.index, s.values, color=c, lw=2 if grp == "total" else 1.5, label=label)
    ax.axhline(0, color="#888", lw=0.8)
    ax.set_title("NSO housing price, y/y change in % (history only)", loc="left", fontsize=10)
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)

    ax = axes[2]
    p = pd.read_csv(PROCESSED / "ub_price_quarterly.csv")
    ub = p[(p.district == UB) & (p.period >= "2018")]
    ax.plot(
        to_quarter_index(ub.period).to_timestamp(how="end"),
        ub.price_m2,
        color="#222",
        lw=2,
        label="average price/m² (spliced, thousand MNT)",
    )
    d = fc_d[fc_d.series.str.contains(UB)].sort_values("h")
    Tq = pd.Period(d.origin.iloc[0], "Q")
    xs = [Tq.to_timestamp(how="end")] + [pd.Period(t, "Q").to_timestamp(how="end") for t in d.target_period]
    last = d.last_level.iloc[0]
    ax.fill_between(
        xs,
        [last] + list(d.level_lo80),
        [last] + list(d.level_hi80),
        color="#1f6feb",
        alpha=0.3,
        lw=0,
        label="80% interval",
    )
    ax.plot(xs, [last] + list(d.level), color="#1f6feb", marker="o", ms=4, lw=2, label="blend forecast")
    ax.axvline(pd.Timestamp("2022-01-01"), color="#c00", ls=":", lw=0.8)
    ax.set_title("UB average price per m² (raw average, affected by the mix of flats sold)", loc="left", fontsize=10)
    ax.legend(fontsize=8, loc="upper left")
    ax.grid(alpha=0.3)

    fig.tight_layout()
    fig.savefig(RESULTS / "forecast_ub.png", dpi=150)
    plt.close(fig)


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    y = load_index()
    prior = long_run_growth_monthly()
    bt = index_backtest(y, prior)
    met = index_metrics(bt)
    met.round(4).to_csv(RESULTS / "index_backtest_metrics.csv", index=False)
    bt.to_csv(RESULTS / "index_backtest_forecasts.csv", index=False)
    fc_idx = index_forecast(y, bt, prior)
    fc_d = district_forecast()
    pd.concat([fc_idx, fc_d], ignore_index=True).round(4).to_csv(RESULTS / "forecast_latest.csv", index=False)
    plot(y, fc_idx, fc_d)

    print(f"long-run growth 2008-2021: {prior:.3f}% per month ({np.expm1(prior * 12 / 100) * 100:.1f}% a year)")
    cols = ["h", "target_period", "growth_pct", "growth_lo80", "growth_hi80", "level"]
    print(f"\nindex forecast from {fc_idx.origin.iloc[0]} (blend):")
    print(fc_idx[fc_idx.model == "blend"][cols].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
