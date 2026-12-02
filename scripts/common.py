"""Small helpers used by more than one script."""

from __future__ import annotations

import time

import numpy as np
import pandas as pd
import requests

from config import BLEND_WEIGHTS, PROCESSED, RAW, UB, USER_AGENT


class DataError(RuntimeError):
    """Raised when a source table no longer looks the way the code expects."""


def http(method: str, url: str, retries: int = 4, **kw) -> requests.Response:
    for attempt in range(retries):
        try:
            r = requests.request(method, url, headers={"User-Agent": USER_AGENT}, timeout=120, **kw)
            if r.status_code == 429:
                time.sleep(10 * (attempt + 1))
                continue
            r.raise_for_status()
            return r
        except requests.RequestException:
            if attempt == retries - 1:
                raise
            time.sleep(2**attempt)
    raise DataError(f"giving up on {url}")


def read_raw(key: str) -> pd.DataFrame:
    """Tidy NSO table saved by fetch_data.py, rows with a value only."""
    path = RAW / f"nso_{key}.csv"
    if not path.exists():
        raise DataError(f"{path.name} is missing; run fetch_data.py first")
    df = pd.read_csv(path, dtype={"period": str})
    for c in df.columns.drop(["value"], errors="ignore"):
        df[c] = df[c].astype(str)
    return df.dropna(subset=["value"])


def pick(df: pd.DataFrame, table: str, **filters) -> pd.Series:
    """Select one series (indexed by period) from a tidy NSO table.

    Labels are compared after stripping whitespace, except when the filter itself has
    leading spaces: NSO uses indentation to tell some rows apart (e.g. ' USD' is the
    period average and '  USD' the end-of-period rate). Fails loudly if nothing matches,
    which usually means NSO renamed a category.
    """
    mask = pd.Series(True, index=df.index)
    for col, label in filters.items():
        col = col.replace("_", " ")
        if col not in df.columns:
            raise DataError(f"{table}: column '{col}' not found (have {list(df.columns)})")
        mask &= (df[col] == label) if label != label.strip() else (df[col].str.strip() == label)
    s = df.loc[mask].set_index("period")["value"].sort_index()
    if s.empty:
        raise DataError(f"{table}: no rows for {filters}")
    if s.index.duplicated().any():
        raise DataError(f"{table}: filter {filters} is not unique")
    return s


def month_to_quarter(periods: pd.Index | pd.Series) -> pd.Series:
    """'YYYY-MM' -> 'YYYY-Qn'."""
    p = pd.PeriodIndex(periods, freq="M").asfreq("Q")
    idx = periods.index if isinstance(periods, pd.Series) else periods
    return pd.Series([f"{x.year}-Q{x.quarter}" for x in p], index=idx)


def to_quarter_index(labels) -> pd.PeriodIndex:
    """'YYYY-Qn' labels -> quarterly PeriodIndex."""
    return pd.PeriodIndex([s.replace("-Q", "Q") for s in labels], freq="Q")


def chain(segments: dict[str, pd.Series]) -> pd.Series:
    """Chain index segments (oldest first) at their first overlap, on the newest base."""
    keys = list(segments)
    out = segments[keys[-1]].dropna()
    for k in reversed(keys[:-1]):
        older = segments[k].dropna()
        overlap = older.index.intersection(out.index)
        if overlap.empty:
            raise DataError(f"index segment {k} does not overlap the next one")
        o = overlap.min()
        out = pd.concat([older[older.index < o] * out[o] / older[o], out]).sort_index()
    return out


def choose_weight(past: pd.DataFrame, fast: str, slow: str, min_obs: int = 8) -> float:
    """Weight on `fast` that minimises past RMSE of w*fast + (1-w)*slow; 0.5 without enough history."""
    if len(past) < min_obs:
        return 0.5
    rmse = [np.sqrt(((w * past[fast] + (1 - w) * past[slow] - past["actual"]) ** 2).mean()) for w in BLEND_WEIGHTS]
    return BLEND_WEIGHTS[int(np.argmin(rmse))]


def long_run_growth_monthly() -> float:
    """Mean monthly log growth (%) of the pre-2022 UB price/m2 series."""
    p = pd.read_csv(PROCESSED / "ub_price_quarterly.csv")
    old = p[(p.district == UB) & (p.regime == "old")]
    return float(old["g1"].dropna().mean() * 100 / 3)


def latest_usd_mnt() -> tuple[str, float]:
    m = pd.read_csv(PROCESSED / "ub_monthly.csv").dropna(subset=["usd_mnt"])
    return m["period"].iloc[-1], float(m["usd_mnt"].iloc[-1])
