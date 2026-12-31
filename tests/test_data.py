"""The saved data: complete, mapped once, and tied to the reported cash balance."""
import gzip
import hashlib
import json

import pandas as pd
import pytest

from conftest import ROOT

PROCESSED = ROOT / "data/processed"
RAW_FOLDERS = sorted((ROOT / "data/raw").glob("20*"))


@pytest.mark.parametrize("folder", RAW_FOLDERS, ids=lambda p: p.name)
def test_raw_files_match_the_download_record(folder):
    record = json.loads((folder / "manifest.json").read_text())
    for table, facts in record["tables"].items():
        content = gzip.decompress((folder / f"{table}.csv.gz").read_bytes())
        assert hashlib.sha256(content).hexdigest() == facts["sha256"], table


def test_every_category_has_one_line():
    mapping = pd.read_csv(ROOT / "mapping/category_mapping.csv", dtype=str, keep_default_na=False)
    assert not mapping.duplicated(["transaction_type", "category", "detail"]).any()
    assert (mapping["line_name"] != "").all()


def test_there_are_5_receipt_lines_11_payment_lines_and_borrowing():
    daily = pd.read_csv(PROCESSED / "daily_line.csv")
    lines = daily.groupby("section")["line_name"].nunique()
    assert lines.to_dict() == {"Receipts": 5, "Payments": 11, "Borrowing": 2}
    assert not daily.duplicated(["record_date", "line_name"]).any()


def test_weeks_tie_to_the_reported_balance():
    weeks = pd.read_csv(PROCESSED / "weekly_cash.csv")
    calculated = weeks["opening_cash"] + weeks["cash_in"] - weeks["cash_out"] + weeks["net_borrowing"]
    gap = (weeks["reported_closing_cash"] - calculated).abs()
    # The source has two gaps. Every other week is within $20 million of rounding.
    assert weeks.loc[gap > 20, "week_start"].tolist() == ["2015-02-16", "2016-02-08"]
    assert (weeks["opening_cash"].iloc[1:].to_numpy() == weeks["reported_closing_cash"].iloc[:-1].to_numpy()).all()
