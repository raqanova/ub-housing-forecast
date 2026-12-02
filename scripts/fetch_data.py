"""Download the NSO and Bank of Mongolia series into data/raw/.

NSO tables come from the PXWeb API at data.1212.mn. Each table is saved three ways:
nso_<key>.json (raw JSON-stat2), nso_<key>_meta.json (variables) and nso_<key>.csv
(long format with English labels and a cleaned `period` column).

    python scripts/fetch_data.py [--only KEY ...]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date
from itertools import product

import pandas as pd

from common import DataError, http
from config import RAW

API = "https://data.1212.mn/api/v1/en/NSO/{path}/{table}"
POLICY_RATE_URL = "https://www.mongolbank.mn/mn/policy-interest-rate/data"

ECON = "Economy, environment"
CONSTR = "Industry, service/Construction"
# key: (PXWeb folder, table id)
NSO_TABLES = {
    "housing_price_index": (f"{ECON}/Housing price index", "DT_NSO_0300_071V0.px"),
    "housing_price_change": (f"{ECON}/Housing price index", "DT_NSO_0300_00V1.px"),
    "apt_price_m2_district_monthly": (f"{ECON}/Housing price index", "DT_NSO_0300_00V4.px"),
    "apt_price_m2_district_quarterly": (f"{ECON}/Housing price index", "DT_NSO_0300_00V3.px"),
    "housing_stock": (f"{ECON}/Housing price index", "DT_NSO_1700_001V1.px"),
    "commissioned_dwellings": (f"{ECON}/Housing price index", "DT_NSO_1700_005V1.px"),
    "cpi_national_index": (f"{ECON}/Consumer Price Index", "DT_NSO_0600_001V3.px"),
    "cpi_national_yoy": (f"{ECON}/Consumer Price Index", "DT_NSO_0600_010V1.px"),
    "cpi_national_mom": (f"{ECON}/Consumer Price Index", "DT_NSO_0600_009V1.px"),
    "cpi_ub_yoy": (f"{ECON}/Consumer Price Index", "DT_NSO_0600_012V1.px"),
    "cpi_ub_mom": (f"{ECON}/Consumer Price Index", "DT_NSO_0600_003V4.px"),
    "money_supply": (f"{ECON}/Money and Finance", "DT_NSO_0700_001V2.px"),
    "exchange_rates": (f"{ECON}/Money and Finance", "DT_NSO_0700_008V1.px"),
    "loan_rates": (f"{ECON}/Money and Finance", "DT_NSO_0700_018V1.px"),
    "mortgage_outstanding": (f"{ECON}/Money and Finance", "DT_NSO_0700_027V1.px"),
    "loans_individuals": (f"{ECON}/Money and Finance", "DT_NSO_0700_031V1.px"),
    "reer_neer": (f"{ECON}/Money and Finance", "DT_NSO_0700_030V1.px"),
    "construction_by_type_q": (CONSTR, "DT_NSO_0902_002V1.px"),
    "construction_cost_index": (CONSTR, "DT_NSO_1100_015V2.px"),
    "construction_cost_index_change": (CONSTR, "DT_NSO_1100_015V3.px"),
    "commissioned_construction_region": (CONSTR, "DT_NSO_0902_009V1.px"),
}

TIME_COLS = {"Month": "M", "Quarter": "Q", "Quarter (cumulative)": "Q", "Year": "Y"}


def jsonstat_to_frame(js: dict) -> pd.DataFrame:
    labels = []
    for d in js["id"]:
        cat = js["dimension"][d]["category"]
        idx = cat["index"]
        order = sorted(idx, key=idx.get) if isinstance(idx, dict) else list(idx)
        labels.append([cat.get("label", {}).get(k, k) for k in order])
    values = js["value"]
    if isinstance(values, dict):  # sparse encoding
        dense = [None] * int(pd.Series(js["size"]).prod())
        for k, v in values.items():
            dense[int(k)] = v
        values = dense
    names = [js["dimension"][d].get("label", d) for d in js["id"]]
    df = pd.DataFrame(list(product(*labels)), columns=names)
    df["value"] = pd.to_numeric(pd.Series(values), errors="coerce")
    return df


def add_period(df: pd.DataFrame) -> pd.DataFrame:
    """Add `period` as YYYY-MM, YYYY-Qn or YYYY.

    NSO time labels are not consistent: quarters appear as both '2025-03' and '2025-3',
    and one month is labelled '22026-08'.
    """
    col = next((c for c in df.columns if c in TIME_COLS), None)
    if col is None:
        return df
    s = df[col].astype(str).str.strip().str.replace(r"^2(20\d\d)", r"\1", regex=True)
    year, sub = s.str.extract(r"^(\d{4})(?:\D+(\d{1,2}))?").T.values
    year, sub = pd.Series(year, index=df.index), pd.Series(sub, index=df.index)
    kind = TIME_COLS[col]
    if kind == "M":
        period = year + "-" + sub.str.zfill(2)
    elif kind == "Q":
        period = year + "-Q" + sub.astype("Int64").astype(str)
    else:
        period = year
    df.insert(0, "period", period)
    return df


def fetch_nso(key: str) -> pd.DataFrame:
    folder, table = NSO_TABLES[key]
    url = API.format(path=folder, table=table)
    try:
        meta = http("GET", url).json()
    except Exception as e:
        raise DataError(f"{key} ({table}): table not found or API changed: {e}") from e
    query = {
        "query": [{"code": v["code"], "selection": {"filter": "all", "values": ["*"]}} for v in meta["variables"]],
        "response": {"format": "json-stat2"},
    }
    js = http("POST", url, json=query).json()
    (RAW / f"nso_{key}_meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    (RAW / f"nso_{key}.json").write_text(json.dumps(js, ensure_ascii=False), encoding="utf-8")
    df = add_period(jsonstat_to_frame(js))
    df.to_csv(RAW / f"nso_{key}.csv", index=False, encoding="utf-8-sig")
    return df


def fetch_policy_rate() -> pd.DataFrame:
    """Policy rate decisions, from the endpoint behind mongolbank.mn/mn/policy-interest-rate."""
    params = {"startDate": "1990-01-01", "endDate": date.today().isoformat()}
    js = http("POST", POLICY_RATE_URL, params=params).json()
    if not js.get("success"):
        raise DataError(f"policy rate: {js.get('data')}")
    (RAW / "mongolbank_policy_rate.json").write_text(json.dumps(js["data"], ensure_ascii=False), encoding="utf-8")
    df = pd.DataFrame(js["data"])
    for c in df.columns.drop("EFFECTIVE_FROM"):
        df[c] = pd.to_numeric(df[c].astype("string").str.replace(",", ""), errors="coerce")
    df = df.rename(columns=str.lower).sort_values("effective_from")
    df.to_csv(RAW / "mongolbank_policy_rate.csv", index=False)
    return df


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--only", nargs="*", choices=list(NSO_TABLES), help="fetch only these NSO tables")
    args = ap.parse_args()
    RAW.mkdir(parents=True, exist_ok=True)

    log, failed = [], []
    jobs = [(k, lambda k=k: fetch_nso(k)) for k in (args.only or NSO_TABLES)]
    if not args.only:
        jobs.append(("policy_rate", fetch_policy_rate))
    for key, job in jobs:
        try:
            df = job()
        except Exception as e:
            failed.append(f"{key}: {e}")
            log.append({"key": key, "rows": 0, "status": f"error: {e}"})
            print(f"FAIL {key}: {e}")
            continue
        log.append({"key": key, "rows": len(df), "status": "ok"})
        print(f"ok   {key:34s} {len(df):7d} rows")
        time.sleep(1)
    if not args.only:
        pd.DataFrame(log).assign(fetched=date.today().isoformat()).to_csv(RAW / "_fetch_log.csv", index=False)
    if failed:
        sys.exit("fetch_data failed for:\n  " + "\n  ".join(failed))


if __name__ == "__main__":
    main()
