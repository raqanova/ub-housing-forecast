"""Paths and settings shared by the scripts."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
LISTINGS = ROOT / "data" / "listings"
RESULTS = ROOT / "results"

USER_AGENT = "ub-housing-forecast/1.0 (non-commercial research)"

UB = "UB_total"  # NSO label "Average" for the six central districts
DISTRICTS = ["Bayangol", "Bayanzurkh", "Chingeltei", "Khan-Uul", "Songinokhairkhan", "Sukhbaatar"]

# Backtests
QUARTERLY_HORIZONS = [1, 2, 4]
QUARTERLY_BACKTEST_START = "2014Q1"
NEW_REGIME_START = "2022Q1"  # NSO price methodology change
MONTHLY_HORIZONS = [1, 3, 6, 12]
MONTHLY_BACKTEST_START = "2023-01"
MACRO_FEATURES = ["real_policy_rate", "mortgage_g4", "usd_mnt_g4", "cpi_ub_yoy"]
BLEND_WEIGHTS = [round(0.1 * i, 1) for i in range(11)]

# Listings / location model
SUKHBAATAR_SQUARE = (47.9189, 106.9176)
NEW_BUILDING_YEARS = 5  # "new" = commissioned within this many years of the scrape date
DISTANCE_BANDS_KM = [0, 2, 4, 6, 10, float("inf")]
DISTANCE_BAND_LABELS = ["0-2 km", "2-4 km", "4-6 km", "6-10 km", "10+ km"]
