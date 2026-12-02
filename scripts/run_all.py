"""Run the whole pipeline in order, stopping at the first step that fails.

    python scripts/run_all.py                # download NSO data and rebuild everything
    python scripts/run_all.py --no-fetch     # reuse data/raw

The location model only runs if there is a listings snapshot in data/listings/.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

from config import LISTINGS

HERE = Path(__file__).resolve().parent


def run(script: str) -> None:
    print(f"\n=== {script}", flush=True)
    start = time.time()
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    result = subprocess.run([sys.executable, str(HERE / script)], env=env)
    if result.returncode != 0:
        sys.exit(f"\nstopped: {script} failed (exit code {result.returncode})")
    print(f"--- {script} done in {time.time() - start:.0f}s", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-fetch", action="store_true", help="skip downloading, use data/raw as it is")
    args = ap.parse_args()

    steps = [] if args.no_fetch else ["fetch_data.py"]
    steps += ["build_dataset.py", "backtest.py", "forecast.py", "forecast_new_vs_existing.py"]
    for script in steps:
        run(script)

    if any(LISTINGS.glob("unegui_*.csv")):
        run("location_model.py")
    else:
        print("\nno listings snapshot in data/listings, skipping location_model.py")


if __name__ == "__main__":
    main()
