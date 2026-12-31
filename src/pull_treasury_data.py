"""Pull the Daily Treasury Statement tables from the Fiscal Data API and save a dated copy.

Source: US Treasury Fiscal Data, Daily Treasury Statement
https://fiscaldata.treasury.gov/datasets/daily-treasury-statement/

Usage: python src/pull_treasury_data.py [--out data/raw]

Every value is saved exactly as the API returns it (as text). Cleaning happens in SQL.
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/dts/"
TABLES = [
    "deposits_withdrawals_operating_cash",
    "operating_cash_balance",
    "inter_agency_tax_transfers",   # Table IV from February 14, 2023
    "federal_tax_deposits",         # Table IV before February 14, 2023
]
PAGE_SIZE = 10000


def fetch_page(table, page):
    query = urllib.parse.urlencode({
        "sort": "record_date,src_line_nbr",
        "page[size]": PAGE_SIZE,
        "page[number]": page,
    })
    url = f"{BASE}{table}?{query}"
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=120) as response:
                return json.load(response)
        except Exception:
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)


def pull_table(table):
    first = fetch_page(table, 1)
    expected = first["meta"]["total-count"]
    fields = list(first["data"][0].keys())
    rows = first["data"]
    pages = range(2, first["meta"]["total-pages"] + 1)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(lambda page: fetch_page(table, page), pages):
            rows.extend(result["data"])
    if len(rows) != expected:
        raise RuntimeError(f"{table}: expected {expected} rows, got {len(rows)}")
    # A page boundary can repeat one row and drop another without changing the count.
    if len({tuple(row.values()) for row in rows}) != len(rows):
        raise RuntimeError(f"{table}: the same row came back more than once")
    return fields, rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="data/raw")
    args = parser.parse_args()
    pulled_at = dt.datetime.now(dt.timezone.utc)
    folder = Path(args.out) / pulled_at.strftime("%Y-%m-%d")
    folder.mkdir(parents=True, exist_ok=True)
    manifest = {"source": BASE, "pulled_at_utc": pulled_at.isoformat(timespec="seconds"), "tables": {}}
    for table in TABLES:
        fields, rows = pull_table(table)
        path = folder / f"{table}.csv"
        with open(path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        dates = [row["record_date"] for row in rows]
        manifest["tables"][table] = {
            "rows": len(rows), "first_date": min(dates), "last_date": max(dates), "sha256": digest,
        }
        print(f"{table}: {len(rows):,} rows, {min(dates)} to {max(dates)}")
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
