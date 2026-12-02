"""Hedonic model of asking prices per m2 against distance from the city centre.

Input is a listings snapshot in data/listings/unegui_YYYYMMDD.csv (or --file). The listings
themselves are not part of the repository.

  price/m2   asking price / area in million MNT; USD prices use the latest NSO monthly USD rate
  distance   great-circle km from Sukhbaatar Square, using the listing's map pin
  new        commissioned within NEW_BUILDING_YEARS of the scrape date, or still under construction

Writes data/listings/clean_YYYYMMDD.csv (not committed) and, in results/: location_effects.csv,
location_ols_coefficients.csv, location_model_cv.csv, price_vs_distance.png, listings_map.html.

These are asking prices from a single snapshot and some map pins are approximate.
"""

from __future__ import annotations

import argparse
import re
from itertools import product
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import folium
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from branca.colormap import LinearColormap
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import GroupKFold, KFold

from common import latest_usd_mnt
from config import (
    DISTANCE_BAND_LABELS,
    DISTANCE_BANDS_KM,
    LISTINGS,
    NEW_BUILDING_YEARS,
    RESULTS,
    SUKHBAATAR_SQUARE,
)

CENTER = SUKHBAATAR_SQUARE
ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services/{}/MapServer/tile/{{z}}/{{y}}/{{x}}"
ESRI_ATTR = "Tiles &copy; Esri &mdash; Esri, HERE, Garmin, &copy; OpenStreetMap contributors"


def haversine_km(lat, lon, lat0: float = CENTER[0], lon0: float = CENTER[1]):
    lat, lon = np.radians(lat), np.radians(lon)
    la0, lo0 = np.radians(lat0), np.radians(lon0)
    a = np.sin((lat - la0) / 2) ** 2 + np.cos(lat) * np.cos(la0) * np.sin((lon - lo0) / 2) ** 2
    return 6371.0 * 2 * np.arcsin(np.sqrt(a))


def num(s: pd.Series) -> pd.Series:
    """First number in a text field ('83 м²' -> 83)."""
    return pd.to_numeric(s.astype(str).str.extract(r"(\d+(?:[.,]\d+)?)")[0].str.replace(",", "."), errors="coerce")


def clean(df: pd.DataFrame, usd_mnt: float) -> tuple[pd.DataFrame, dict]:
    log = {"raw": len(df)}
    df = df.drop_duplicates("listing_id")
    df = df[df["fetched"].astype(str) == "True"].copy()
    log["fetched"] = len(df)
    df["area_m2"] = num(df["area_text"])
    df["floor_n"] = num(df["floor"])
    df["total_floors_n"] = num(df["total_floors"])
    df["year_built_n"] = num(df["year_built"])
    df["rooms"] = num(df["rubric_slug"])
    price = pd.to_numeric(df["price_raw"], errors="coerce")
    df["price_mnt"] = np.where(df["currency"].astype(str).str.upper() == "USD", price * usd_mnt, price)
    # Some sellers type the price per m2 into the total price field. A "total" of 1-30 million
    # MNT is not a plausible flat price, so treat it as per m2.
    per_m2 = df["price_mnt"].between(1e6, 30e6) & (df["area_m2"] >= 15)
    df["price_basis"] = np.where(per_m2, "per_m2_inferred", "total")
    df.loc[per_m2, "price_mnt"] *= df.loc[per_m2, "area_m2"]
    df["price_m2_mn"] = df["price_mnt"] / df["area_m2"] / 1e6

    loc = df["location"].fillna(df.get("location_detail", "")).astype(str).str.split(" — ")
    df["city"], df["district"], df["area_name"] = loc.str[0], loc.str[1], loc.str[2]
    df = df[df["city"] == "Улаанбаатар"].copy()
    log["ub"] = len(df)
    df["dist_km"] = haversine_km(df["lat"].astype(float), df["lon"].astype(float))

    scrape_year = pd.to_datetime(df["scrape_date"]).dt.year
    status = df["construction_status"].fillna("")
    df["under_construction"] = status.ne("") & ~status.str.contains("Ашиглалтад орсон")
    df["is_new"] = (df["year_built_n"] >= scrape_year - NEW_BUILDING_YEARS) | df["under_construction"]
    df["age_group"] = np.where(df["is_new"], "new", "older")

    df = df[df["area_m2"].between(15, 400) & df["price_m2_mn"].between(1, 20)]
    log["after_outliers"] = len(df)
    df = df[df["dist_km"].notna() & (df["dist_km"] <= 30)]  # no pin, or a satellite town
    log["within_30km"] = len(df)
    df = df.drop_duplicates(subset=["lat", "lon", "area_m2", "price_mnt"])  # reposts
    log["after_repost_dedup"] = len(df)

    df["dist_band"] = pd.cut(df["dist_km"], DISTANCE_BANDS_KM, labels=DISTANCE_BAND_LABELS, right=False)
    df["floor_cat"] = pd.cut(df["floor_n"], [-np.inf, 1, 5, 12, np.inf], labels=["1", "2-5", "6-12", "13+"])
    df["top_floor"] = (df["floor_n"] == df["total_floors_n"]).astype(int)
    df["log_pm2"] = np.log(df["price_m2_mn"])
    df["log_area"] = np.log(df["area_m2"])
    df["rooms_c"] = df["rooms"].clip(upper=5).fillna(0).astype(int).astype(str)
    df["new"] = df["is_new"].astype(int)
    df["d1"] = df["dist_km"]
    df["d4"] = (df["dist_km"] - 4).clip(lower=0)
    df["d10"] = (df["dist_km"] - 10).clip(lower=0)
    return df, log


def summarise(grouped) -> pd.DataFrame:
    return grouped.agg(n="count", median="median", p25=lambda x: x.quantile(0.25), p75=lambda x: x.quantile(0.75))


def band_table(df: pd.DataFrame) -> pd.DataFrame:
    by_age = summarise(df.groupby(["dist_band", "age_group"], observed=True)["price_m2_mn"]).reset_index()
    total = summarise(df.groupby("dist_band", observed=True)["price_m2_mn"]).reset_index().assign(age_group="all")
    return pd.concat([by_age, total]).sort_values(["dist_band", "age_group"])


CONTROLS = "log_area + C(rooms_c) + C(floor_cat) + top_floor"
OLS_FORMULAS = {
    "linear_distance": f"log_pm2 ~ d1 + new + {CONTROLS}",
    "linear_distance_plus_district": f"log_pm2 ~ d1 + new + {CONTROLS} + C(district)",
    "piecewise_distance": f"log_pm2 ~ d1 + d4 + d10 + new + new:d1 + {CONTROLS}",
}


def fit_ols(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    rows, fits = [], {}
    d = df.dropna(subset=["floor_cat"])
    for name, formula in OLS_FORMULAS.items():
        res = smf.ols(formula, data=d).fit(cov_type="HC1")
        fits[name] = res
        for term in res.params.index:
            rows.append(
                {
                    "model": name,
                    "term": term,
                    "coef": res.params[term],
                    "se_hc1": res.bse[term],
                    "pct_effect": np.expm1(res.params[term]) * 100,
                    "p_value": res.pvalues[term],
                    "n": int(res.nobs),
                    "r2": res.rsquared,
                }
            )
    return pd.DataFrame(rows), fits


def cv_compare(df: pd.DataFrame) -> pd.DataFrame:
    """5-fold CV of OLS against gradient boosting.

    Besides random folds, listings are grouped by map pin rounded to about 100 m, so flats in the
    same building never end up in both the training and the test fold. With random folds a
    flexible model can memorise neighbouring flats and look better than it is on a new building.
    """
    d = df.dropna(subset=["floor_cat"]).reset_index(drop=True)
    feats = ["dist_km", "lat", "lon", "area_m2", "rooms", "floor_n", "total_floors_n", "year_built_n", "new"]
    X = d[feats].astype(float)
    X["district_code"] = d["district"].astype("category").cat.codes
    y = d["log_pm2"].values
    building = (d["lat"].round(3).astype(str) + "_" + d["lon"].round(3).astype(str)).values
    schemes = {
        "random": list(KFold(5, shuffle=True, random_state=0).split(d)),
        "grouped_by_building": list(GroupKFold(5).split(d, groups=building)),
    }
    models = [
        ("OLS linear distance + district", OLS_FORMULAS["linear_distance_plus_district"]),
        ("OLS piecewise distance", OLS_FORMULAS["piecewise_distance"]),
        ("gradient boosting", "gbm"),
        ("median of training set", "median"),
    ]
    out = []
    for (name, spec), (scheme, splits) in product(models, schemes.items()):
        err_log, err_lvl = [], []
        for tr, te in splits:
            if spec == "gbm":
                gbm = HistGradientBoostingRegressor(
                    max_iter=400,
                    learning_rate=0.05,
                    max_leaf_nodes=31,
                    min_samples_leaf=20,
                    categorical_features=[X.columns.get_loc("district_code")],
                    random_state=0,
                )
                pred = gbm.fit(X.iloc[tr], y[tr]).predict(X.iloc[te])
            elif spec == "median":
                pred = np.full(len(te), np.median(y[tr]))
            else:
                pred = smf.ols(spec, data=d.iloc[tr]).fit().predict(d.iloc[te]).values
            err_log += list(np.abs(pred - y[te]))
            err_lvl += list(np.abs(np.exp(pred) - np.exp(y[te])))
        out.append(
            {
                "model": name,
                "cv": scheme,
                "cv_mae_log": np.mean(err_log),
                "cv_mae_approx_pct": np.expm1(np.mean(err_log)) * 100,
                "cv_mae_mn_mnt_per_m2": np.mean(err_lvl),
                "n": len(d),
                "folds": 5,
            }
        )
    return pd.DataFrame(out)


def plot(df: pd.DataFrame, fits: dict) -> None:
    """Median and interquartile range per 1 km; bins with fewer than 10 listings are left out."""
    fig, ax = plt.subplots(figsize=(10, 6))
    labels = {"new": f"new (last {NEW_BUILDING_YEARS} years or under construction)", "older": "older"}
    for group, color in [("new", "#1f6feb"), ("older", "#d29922")]:
        s = df[df.age_group == group]
        bins = pd.cut(s.dist_km, np.arange(0, 21, 1.0))
        g = s.groupby(bins, observed=True)["price_m2_mn"]
        stats = pd.DataFrame({"median": g.median(), "p25": g.quantile(0.25), "p75": g.quantile(0.75), "n": g.count()})
        stats = stats[stats["n"] >= 10]
        mids = [iv.mid for iv in stats.index]
        ax.fill_between(mids, stats["p25"], stats["p75"], color=color, alpha=0.15, lw=0)
        ax.plot(mids, stats["median"], color=color, lw=2.5, marker="o", ms=4, label=f"{labels[group]}, n={len(s)}")
    ax.set_xlim(0, 15)
    ax.set_ylim(0, None)
    ax.set_xlabel("distance from Sukhbaatar Square, km")
    ax.set_ylabel("asking price, million MNT per m²")
    b = fits["linear_distance"].params["d1"]
    ax.set_title(
        f"Median asking price per m² by distance ({df.scrape_date.iloc[0]}), shaded: middle 50%; "
        f"OLS: {np.expm1(b) * 100:+.1f}% per km",
        loc="left",
        fontsize=10,
    )
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(RESULTS / "price_vs_distance.png", dpi=150)
    plt.close(fig)


def make_map(df: pd.DataFrame) -> None:
    # OSM tiles refuse pages opened from file:// and CARTO now needs a key, so Esri tiles are used.
    m = folium.Map(location=CENTER, zoom_start=12, tiles=None)
    folium.TileLayer(
        ESRI.format("Canvas/World_Light_Gray_Base"), attr=ESRI_ATTR, name="Esri light gray", max_zoom=16
    ).add_to(m)
    folium.TileLayer(
        ESRI.format("World_Street_Map"), attr=ESRI_ATTR, name="Esri streets", max_zoom=19, show=False
    ).add_to(m)

    lo, hi = df.price_m2_mn.quantile([0.05, 0.95])
    cmap = LinearColormap(["#2c7bb6", "#ffffbf", "#d7191c"], vmin=lo, vmax=hi)
    for r in df.itertuples():
        folium.CircleMarker(
            [r.lat, r.lon],
            radius=3,
            weight=0,
            fill=True,
            fill_opacity=0.7,
            color=cmap(min(max(r.price_m2_mn, lo), hi)),
            tooltip=(
                f"{r.price_m2_mn:.2f} mn/m² | {r.area_m2:.0f} m² | {r.district} | "
                f"{'new' if r.new else 'older'} | {r.dist_km:.1f} km"
            ),
        ).add_to(m)
    folium.Marker(CENTER, tooltip="Sukhbaatar Square / Сүхбаатарын талбай").add_to(m)

    rings = folium.FeatureGroup(name="distance rings (2/4/6/10 km)")
    for km in DISTANCE_BANDS_KM[1:-1]:
        folium.Circle(CENTER, radius=km * 1000, color="#555", weight=1, fill=False, dash_array="4 4").add_to(rings)
        label = f'<div style="font-size:11px;color:#333;white-space:nowrap">{km:g} km</div>'
        folium.Marker([CENTER[0] + km / 111.2, CENTER[1]], icon=folium.DivIcon(html=label)).add_to(rings)
    rings.add_to(m)

    stops = np.linspace(lo, hi, 5)
    gradient = ", ".join(cmap(v) for v in stops)
    ticks = "".join(
        f'<span style="position:absolute;left:{i * 25}%;transform:translateX(-50%)">{v:.1f}</span>'
        for i, v in enumerate(stops)
    )
    legend = f"""
    <div style="position:fixed;bottom:24px;left:12px;z-index:9999;background:rgba(255,255,255,.92);
                padding:8px 14px 22px;border-radius:6px;box-shadow:0 1px 4px rgba(0,0,0,.3);
                font:12px sans-serif;width:240px">
      <div style="margin-bottom:4px"><b>Asking price, million MNT / m²</b><br>Зарын үнэ, сая ₮ / м²</div>
      <div style="height:12px;background:linear-gradient(to right, {gradient});border:1px solid #999"></div>
      <div style="position:relative;height:14px;margin-top:2px">{ticks}</div>
      <div style="color:#666;font-size:11px">colours clipped at the 5th and 95th percentile; n = {len(df)}</div>
    </div>"""
    m.get_root().html.add_child(folium.Element(legend))
    folium.LayerControl(collapsed=False).add_to(m)
    m.save(str(RESULTS / "listings_map.html"))


def latest_listings() -> Path:
    files = sorted(LISTINGS.glob("unegui_*.csv"))
    if not files:
        raise SystemExit("no listings snapshot in data/listings")
    return files[-1]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--file", type=Path, help="listings CSV (default: latest data/listings/unegui_*.csv)")
    args = ap.parse_args()
    path = args.file or latest_listings()

    fx_period, usd_mnt = latest_usd_mnt()
    df, log = clean(pd.read_csv(path), usd_mnt)
    stamp = re.search(r"\d{8}", path.name).group(0)
    df.drop(columns=["title"], errors="ignore").to_csv(
        LISTINGS / f"clean_{stamp}.csv", index=False, encoding="utf-8-sig"
    )

    RESULTS.mkdir(exist_ok=True)
    band_table(df).round(3).to_csv(RESULTS / "location_effects.csv", index=False)
    coefs, fits = fit_ols(df)
    coefs.round(5).to_csv(RESULTS / "location_ols_coefficients.csv", index=False)
    cv = cv_compare(df)
    cv.round(4).to_csv(RESULTS / "location_model_cv.csv", index=False)
    plot(df, fits)
    make_map(df)

    year = int(df.scrape_date.iloc[0][:4])
    print(f"{path.name}: {log}")
    print(
        f"USD/MNT {usd_mnt:,.0f} ({fx_period}); new = built {year - NEW_BUILDING_YEARS} or later, or under construction"
    )
    print(f"share new {df.new.mean():.2f}")
    key = coefs[coefs.term.isin(["d1", "new"]) & (coefs.model == "linear_distance")]
    print(key[["term", "pct_effect", "se_hc1", "n", "r2"]].round(3).to_string(index=False))
    print(cv[["model", "cv", "cv_mae_approx_pct"]].round(1).to_string(index=False))


if __name__ == "__main__":
    main()
