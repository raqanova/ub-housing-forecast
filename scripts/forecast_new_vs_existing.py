"""12-month growth forecast for new and existing flats in Ulaanbaatar.

Two targets per flat type:
  - the NSO y/y change of the hedonic price index (preferred, it controls for the mix of flats)
  - 12-month log growth of the raw NSO average price per m2 (affected by mix)

Model as in forecast.py: w * (growth over the last 12 months) + (1 - w) * long-run mean growth,
with w picked from past errors only. The 80% interval uses the 10th and 90th percentiles of the
out-of-sample errors. The implied price is the latest average price/m2 times the forecast growth.

Writes results/forecast_new_vs_existing.csv and results/levels_new_vs_existing.csv.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from common import choose_weight, long_run_growth_monthly, pick, read_raw
from config import PROCESSED, RESULTS, UB

H = 12
FLAT_TYPES = {"new": "Annual change of new apartment price", "existing": "Annual change of old apartment price"}


def nso_yoy(group: str) -> pd.Series:
    """NSO y/y % change as 12-month log growth * 100; original method first, updated method after."""
    c = read_raw("housing_price_change")
    orig = pick(c, "housing_price_change", Indicator="Annual change", Groups=group)
    star = pick(c, "housing_price_change", Indicator="Annual change*", Groups=group)
    s = orig.combine_first(star).sort_index()
    s.index = pd.PeriodIndex(s.index, freq="M")
    return np.log1p(s / 100) * 100


def raw_growth(kind: str) -> tuple[pd.Series, pd.Series]:
    m = pd.read_csv(PROCESSED / "ub_monthly.csv")
    lvl = m.set_index(pd.PeriodIndex(m["period"], freq="M"))[f"price_m2_{kind}_{UB}"].dropna()
    g12 = (np.log(lvl) - np.log(lvl.shift(12, freq="M").reindex(lvl.index))) * 100
    return g12.dropna(), lvl


def rmse(e: pd.Series) -> float:
    return float(np.sqrt((e**2).mean()))


def backtest_and_forecast(g12: pd.Series, lr: float) -> dict:
    """g12[t] is growth over the 12 months to t; the forecast made at t is for g12[t + 12]."""
    bt = pd.DataFrame(
        [{"origin": t, "persist": g12[t], "lr": lr, "actual": g12[t + H]} for t in g12.index if t + H in g12.index]
    ).set_index("origin")
    blend = []
    for o in bt.index:
        w = choose_weight(bt[bt.index + H <= o], "persist", "lr", min_obs=6)
        blend.append(w * bt.loc[o, "persist"] + (1 - w) * lr)
    bt["blend"] = blend
    err = bt["actual"] - bt["blend"]

    w_now = choose_weight(bt, "persist", "lr", min_obs=6)
    T = g12.index.max()
    point = w_now * g12[T] + (1 - w_now) * lr
    return {
        "origin": str(T),
        "last_12m_growth_pct": np.expm1(g12[T] / 100) * 100,
        "w_persist": w_now,
        "growth_pct": np.expm1(point / 100) * 100,
        "growth_lo80": np.expm1((point + err.quantile(0.10)) / 100) * 100,
        "growth_hi80": np.expm1((point + err.quantile(0.90)) / 100) * 100,
        "n_backtest": len(bt),
        "bt_first_origin": str(bt.index.min()),
        "rmse_blend": rmse(err),
        "rmse_persist": rmse(bt["actual"] - bt["persist"]),
        "rmse_longrun": rmse(bt["actual"] - lr),
        "rmse_naive": rmse(bt["actual"]),
    }


def latest_levels() -> pd.DataFrame:
    m = pd.read_csv(PROCESSED / "ub_monthly.csv").set_index("period")
    T = m.index.max()
    prev = str(pd.Period(T, "M") - 12)
    rows = []
    for c in [c for c in m.columns if c.startswith("price_m2_")]:
        _, _, kind, district = c.split("_", 3)
        now, before = m.at[T, c], m[c].get(prev, np.nan)
        rows.append(
            {
                "district": district,
                "apartment_type": kind,
                "period": T,
                "price_m2_mn_mnt": now / 1000,
                "price_m2_year_ago_mn_mnt": before / 1000,
                "raw_yoy_pct": (now / before - 1) * 100,
            }
        )
    return pd.DataFrame(rows).sort_values(["apartment_type", "district"])


def main() -> None:
    lr = long_run_growth_monthly() * 12
    rows = []
    for kind, group in FLAT_TYPES.items():
        g_raw, lvl = raw_growth(kind)
        last = lvl.iloc[-1] / 1000
        for target, g in [("NSO y/y index (preferred)", nso_yoy(group)), ("raw avg price/m2", g_raw)]:
            r = backtest_and_forecast(g, lr)
            r.update(
                {
                    "apartment_type": kind,
                    "growth_target": target,
                    "target_period": str(pd.Period(r["origin"], "M") + H),
                    "price_m2_latest_period": str(lvl.index.max()),
                    "price_m2_latest_mn_mnt": last,
                    "implied_price_m2_mn_mnt": last * (1 + r["growth_pct"] / 100),
                    "implied_price_m2_lo80_mn_mnt": last * (1 + r["growth_lo80"] / 100),
                    "implied_price_m2_hi80_mn_mnt": last * (1 + r["growth_hi80"] / 100),
                }
            )
            rows.append(r)
    cols = [
        "apartment_type", "growth_target", "origin", "target_period", "last_12m_growth_pct", "w_persist",
        "growth_pct", "growth_lo80", "growth_hi80", "price_m2_latest_period", "price_m2_latest_mn_mnt",
        "implied_price_m2_mn_mnt", "implied_price_m2_lo80_mn_mnt", "implied_price_m2_hi80_mn_mnt",
        "n_backtest", "bt_first_origin", "rmse_blend", "rmse_persist", "rmse_longrun", "rmse_naive",
    ]  # fmt: skip
    fc = pd.DataFrame(rows)[cols]
    RESULTS.mkdir(exist_ok=True)
    fc.round(3).to_csv(RESULTS / "forecast_new_vs_existing.csv", index=False)
    latest_levels().round(3).to_csv(RESULTS / "levels_new_vs_existing.csv", index=False)

    show = ["apartment_type", "growth_target", "growth_pct", "growth_lo80", "growth_hi80", "implied_price_m2_mn_mnt"]
    print(fc[show].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
