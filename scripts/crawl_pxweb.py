"""List every table in the NSO PXWeb database (path, id, title, last update).

Useful for finding table ids when NSO moves or replaces a table.

    python scripts/crawl_pxweb.py [--lang en|mn]

Writes data/meta/nso_tables_<lang>.csv.
"""

from __future__ import annotations

import argparse
from urllib.parse import quote

import pandas as pd

from common import http
from config import ROOT

BASE = "https://data.1212.mn/api/v1/{lang}/NSO"


def walk(base: str, path: str = "") -> list[dict]:
    rows = []
    for item in http("GET", quote(base + (f"/{path}" if path else ""), safe=":/")).json():
        sub = f"{path}/{item['id']}" if path else item["id"]
        if item["type"] == "l":
            rows += walk(base, sub)
        elif item["type"] == "t":
            rows.append({"path": path, "id": item["id"], "title": item["text"], "updated": item.get("updated", "")})
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lang", choices=["en", "mn"], default="en")
    args = ap.parse_args()
    out = ROOT / "data" / "meta" / f"nso_tables_{args.lang}.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    rows = walk(BASE.format(lang=args.lang))
    pd.DataFrame(rows).to_csv(out, index=False)
    print(f"{len(rows)} tables -> {out}")


if __name__ == "__main__":
    main()
