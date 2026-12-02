"""Build the processed datasets from data/raw (run fetch_data.py first).

Writes to data/processed/:
  ub_price_quarterly.csv  price per m2 by district, old and new NSO series spliced (thousand MNT)
  ub_monthly.csv          monthly panel from 2022: price levels, chained index, macro
  macro_quarterly.csv     quarterly macro variables aligned with the price panel
  SPLICE_NOTES.md         how the 2021Q4 -> 2022Q1 break was bridged
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from common import chain, month_to_quarter, pick, read_raw
from config import DISTRICTS, PROCESSED, RAW, UB


def district_table(key: str) -> pd.DataFrame:
    df = read_raw(key).rename(columns={"District": "district"})
    df["district"] = df["district"].replace({"Average": UB})
    missing = set(DISTRICTS + [UB]) - set(df["district"])
    if missing:
        raise ValueError(f"{key}: districts missing {sorted(missing)}")
    return df


def build_prices() -> tuple[pd.DataFrame, dict]:
    old = district_table("apt_price_m2_district_quarterly")
    old = old.pivot_table(index="period", columns="district", values="value")  # thousand MNT/m2

    new = district_table("apt_price_m2_district_monthly")
    new["type"] = new["Indicator"].map(
        {"Average price of new apartment": "new", "Average price of old apartment": "existing"}
    )
    if new["type"].isna().any():
        raise ValueError(f"apt_price_m2_district_monthly: unexpected Indicator {new['Indicator'].unique()}")
    new["value"] *= 1000  # million -> thousand MNT/m2
    new_m = new.pivot_table(index="period", columns=["type", "district"], values="value")

    # NSO publishes no combined level after 2022, so "all apartments" is the mean of new and existing.
    all_m = (new_m["new"] + new_m["existing"]) / 2
    quarter = month_to_quarter(all_m.index.to_series())
    nobs = all_m.groupby(quarter).size()
    new_q = all_m.groupby(quarter).mean()
    # complete quarters only; 2022Q1 has Feb and Mar and is needed for the splice
    new_q = new_q[(nobs.reindex(new_q.index) == 3) | (new_q.index == "2022-Q1")]

    chg = read_raw("housing_price_change")
    total = "Annual change of total housing price"
    g_m = pick(chg, "housing_price_change", Indicator="Annual change", Groups=total)
    g_star = pick(chg, "housing_price_change", Indicator="Annual change*", Groups=total)
    g = g_m.loc[["2022-01", "2022-02", "2022-03"]].mean() / 100
    k = new_q.loc["2022-Q1"] / (old.loc["2021-Q1"] * (1 + g))

    rows = []
    for d in [UB] + DISTRICTS:
        o = pd.DataFrame({"price_m2": old[d] * k[d], "price_m2_unadjusted": old[d], "regime": "old"})
        n = pd.DataFrame({"price_m2": new_q[d], "price_m2_unadjusted": new_q[d], "regime": "new"})
        n["n_months"] = nobs.reindex(n.index)
        rows.append(pd.concat([o, n]).assign(district=d))
    panel = pd.concat(rows).rename_axis("period").reset_index()
    panel["splice_factor"] = np.where(panel["regime"] == "old", panel["district"].map(k), 1.0)
    panel = panel[["period", "district", "price_m2", "regime", "price_m2_unadjusted", "splice_factor", "n_months"]]
    panel["log_price"] = np.log(panel["price_m2"])
    panel = panel.sort_values(["district", "period"])
    panel["g1"] = panel.groupby("district")["log_price"].diff()
    panel["g4"] = panel.groupby("district")["log_price"].diff(4)

    info = {
        "g": g,
        "k": k,
        "new_q1": new_q.loc["2022-Q1"],
        "old_q1": old.loc["2021-Q1"],
        "old_q4": old.loc["2021-Q4"],
        "new_m": new_m,
        # y/y for the monthly file: original method where available, updated (*) method after
        "g_m": g_m.combine_first(g_star),
    }
    return panel, info


def monthly_macro() -> pd.DataFrame:
    # UB CPI: chain m/m changes, preferring the newest base each month; 2023 average = 100
    cu = read_raw("cpi_ub_mom")
    cu = cu[cu["Group"] == "Overall index"]
    base_rank = {"2015=100": 1, "2020=100": 2, "2023=100": 3}
    cu = cu.assign(r=cu["Reference year"].map(base_rank)).sort_values("r").groupby("period")["value"].last()
    cpi_ub = (1 + cu.sort_index() / 100).cumprod()
    cpi_ub = cpi_ub / cpi_ub.loc["2023-01":"2023-12"].mean() * 100

    cn = read_raw("cpi_national_index")
    cpi_nat = chain({b: pick(cn, "cpi_national_index", Group="Overall  index", Reference_year=b) for b in base_rank})

    pr = pd.read_csv(RAW / "mongolbank_policy_rate.csv", parse_dates=["effective_from"])
    daily = pr.set_index("effective_from")["policy_rate"].resample("D").ffill()
    daily = daily.reindex(pd.date_range(daily.index.min(), pd.Timestamp.today().normalize()), method="ffill")
    policy = daily.resample("ME").last()
    policy.index = policy.index.strftime("%Y-%m")

    m = pd.DataFrame(
        {
            "cpi_ub": cpi_ub,
            "cpi_national": cpi_nat,
            "policy_rate": policy,
            "mortgage_bn": pick(
                read_raw("mortgage_outstanding"),
                "mortgage_outstanding",
                Indicators="Outstanding mortgage loans issued to individuals, by billion togrogs",
            ),
            # leading spaces matter: ' USD' is the period average, '  USD' end of period
            "usd_mnt": pick(read_raw("exchange_rates"), "exchange_rates", Indicators=" USD"),
            "m2_bn": pick(read_raw("money_supply"), "money_supply", Indicators="Money M2"),
            # MNT-denominated loans to individuals
            "loan_rate_individuals_mnt": pick(read_raw("loan_rates"), "loan_rates", Indicators="  Individuals"),
        }
    ).sort_index()
    m.index.name = "period"
    return m[m.index >= "2001-01"]


def construction_cost_q() -> pd.Series:
    a = pick(
        read_raw("construction_cost_index"),
        "construction_cost_index",
        Indicator="2015=100",
        Classification="Residential buildings",
    )
    b = pick(
        read_raw("construction_cost_index_change"),
        "construction_cost_index_change",
        Indicator="2024=100",
        Classification="Residential buildings",
    )
    return chain({"2015": a, "2024": b}).rename("constr_cost_resid")


def quarterly_macro(m: pd.DataFrame) -> pd.DataFrame:
    q = m.assign(q=month_to_quarter(m.index.to_series()))
    agg = q.groupby("q").agg(
        cpi_ub=("cpi_ub", "mean"),
        cpi_national=("cpi_national", "mean"),
        policy_rate=("policy_rate", "mean"),
        mortgage_bn=("mortgage_bn", "last"),
        usd_mnt=("usd_mnt", "mean"),
        m2_bn=("m2_bn", "last"),
        loan_rate_individuals_mnt=("loan_rate_individuals_mnt", "mean"),
        n=("cpi_ub", "count"),
    )
    agg = agg[agg["n"] == 3].drop(columns="n").join(construction_cost_q())
    agg.index.name = "period"
    agg["cpi_ub_yoy"] = np.log(agg["cpi_ub"]).diff(4) * 100
    agg["real_policy_rate"] = agg["policy_rate"] - agg["cpi_ub_yoy"]
    agg["mortgage_g4"] = np.log(agg["mortgage_bn"]).diff(4) * 100
    agg["usd_mnt_g4"] = np.log(agg["usd_mnt"]).diff(4) * 100
    agg["m2_g4"] = np.log(agg["m2_bn"]).diff(4) * 100
    agg["constr_cost_g4"] = np.log(agg["constr_cost_resid"]).diff(4) * 100
    agg["cpi_ub_g1"] = np.log(agg["cpi_ub"]).diff() * 100
    return agg.reset_index()


def build_monthly(m: pd.DataFrame, info: dict) -> pd.DataFrame:
    hp = read_raw("housing_price_index")
    updated = [r for r in hp["Reference period"].unique() if r.startswith("2023.I=1.0*")]
    if len(updated) != 1:
        raise ValueError(f"housing_price_index: expected one updated-model series, got {updated}")
    idx = chain(
        {
            "2022": pick(hp, "housing_price_index", Reference_period="2022.I=1.0"),
            "2023*": pick(hp, "housing_price_index", Reference_period=updated[0]),
        }
    ).rename("price_index_chained")
    nm = info["new_m"].copy()
    nm.columns = [f"price_m2_{t}_{d}" for t, d in nm.columns]
    out = pd.DataFrame(idx).join(nm, how="outer").join(info["g_m"].rename("price_yoy_total_pct"))
    out = out.join(m[["cpi_ub", "policy_rate", "mortgage_bn", "usd_mnt", "m2_bn"]], how="left")
    out["d_mortgage_bn"] = m["mortgage_bn"].diff().reindex(out.index)
    out["cpi_ub_yoy"] = (np.log(m["cpi_ub"]).diff(12) * 100).reindex(out.index)
    out.index.name = "period"
    return out[out.index >= "2022-01"].reset_index()


def splice_notes(info: dict) -> str:
    k, g = info["k"], info["g"]
    lines = [
        "# Splice of the quarterly price per m2 series (2021Q4 to 2022Q1)",
        "",
        "- Old series (`regime=old`): NSO DT_NSO_0300_00V3, quarterly 2007Q4-2021Q4, thousand MNT/m2, all apartments.",
        "- New series (`regime=new`): NSO DT_NSO_0300_00V4, monthly from 2022-02, million MNT/m2, new and "
        "existing flats separately. Converted to thousand MNT; all apartments = simple mean of new and "
        "existing, since no combined level is published. Quarters are means of their months. 2022Q1 uses "
        "Feb and Mar only (Jan is not published) and an incomplete latest quarter is dropped.",
        f"- Bridge: NSO y/y change of the total housing price (DT_NSO_0300_00V1), average of 2022-01..03 = "
        f"{g * 100:.2f}%. Each district's old series is multiplied by k so that "
        "new(2022Q1) / (k * old(2021Q1)) = 1 + g. The same city-wide g is used for every district because "
        "no district y/y is published.",
        "",
        "| district | old 2021Q1 | old 2021Q4 | new 2022Q1 | k | implied 2021Q4 to 2022Q1 |",
        "|---|---|---|---|---|---|",
    ]
    for d in [UB] + DISTRICTS:
        imp = info["new_q1"][d] / (info["old_q4"][d] * k[d]) - 1
        lines.append(
            f"| {d} | {info['old_q1'][d]:.1f} | {info['old_q4'][d]:.1f} | {info['new_q1'][d]:.1f} "
            f"| {k[d]:.3f} | {imp * 100:+.1f}% |"
        )
    raw_jump = (info["new_q1"][UB] / info["old_q4"][UB] - 1) * 100
    lines += [
        "",
        f"Without the splice the city average jumps {raw_jump:+.0f}% from 2021Q4 to 2022Q1. "
        "That is the change of method, not a price move.",
        "",
        "Caveats: only the level of the old series is rescaled, its growth rates are untouched. The splice "
        "trusts the new method's own 2022 y/y. The district factors differ a lot, so the two methods also "
        "disagree on how districts compare.",
        "",
        "`price_index_chained` in `ub_monthly.csv` is the 2022.I=1 index chained onto the 2023.I=1* "
        "(updated regression model) index at 2023-01, so 2023-01 = 1.0. `price_yoy_total_pct` uses the "
        "original-method y/y while it is published and the updated (*) method after that.",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    panel, info = build_prices()
    m = monthly_macro()
    macro_q = quarterly_macro(m)
    monthly = build_monthly(m, info)

    # real prices, deflated by UB CPI (2023 = 100)
    panel = panel.merge(macro_q[["period", "cpi_ub"]], on="period", how="left")
    panel["log_price_real"] = panel["log_price"] - np.log(panel["cpi_ub"] / 100)
    panel["g1_real"] = panel.groupby("district")["log_price_real"].diff()
    panel = panel.drop(columns="cpi_ub")

    panel.to_csv(PROCESSED / "ub_price_quarterly.csv", index=False)
    monthly.to_csv(PROCESSED / "ub_monthly.csv", index=False)
    macro_q.to_csv(PROCESSED / "macro_quarterly.csv", index=False)
    (PROCESSED / "SPLICE_NOTES.md").write_text(splice_notes(info), encoding="utf-8")

    print(
        f"quarterly {panel.period.min()}..{panel.period.max()}, monthly {monthly.period.min()}..{monthly.period.max()}"
    )
    print(f"splice: g = {info['g'] * 100:.2f}%, k(UB) = {info['k'][UB]:.3f}")


if __name__ == "__main__":
    main()
