"""Every saved forecast adds up, and its workbook gives the same numbers."""
import json

import numpy as np
import pandas as pd
import pytest
from openpyxl import load_workbook

from conftest import ROOT

FOLDERS = sorted(p.parent for p in (ROOT / "forecasts").glob("*/facts.json"))


def read(folder):
    return (json.loads((folder / "facts.json").read_text()), pd.read_csv(folder / "forecast.csv"),
            pd.read_csv(folder / "weekly_summary.csv"))


@pytest.mark.parametrize("folder", FOLDERS, ids=lambda p: p.name)
def test_lines_add_up_to_the_weekly_balance(folder):
    facts, lines, weeks = read(folder)
    assert len(weeks) == 13 and lines["line"].nunique() == 16
    signed = lines["amount"].where(lines["section"] == "Receipts", -lines["amount"])
    net = signed.groupby(lines["week"]).sum()
    balance = facts["opening_cash"] + net.cumsum()
    # Each line is rounded to the nearest million, so allow half a million per line per week.
    assert np.abs(balance.to_numpy() - weeks["cash_without_new_borrowing"].to_numpy()).max() < 16 * 13 * 0.5


@pytest.mark.parametrize("folder", FOLDERS, ids=lambda p: p.name)
def test_borrowing_keeps_the_low_end_of_the_range_above_the_minimum(folder):
    facts, _, weeks = read(folder)
    assert (weeks["lower_80"] <= weeks["cash_without_new_borrowing"]).all()
    assert (weeks["cash_without_new_borrowing"] <= weeks["upper_80"]).all()
    assert (weeks["lower_80"] + weeks["borrowing_needed_to_date"] >= facts["minimum"] - 1).all()
    assert (weeks["borrowing_needed_to_date"].diff().dropna() >= 0).all()


@pytest.mark.parametrize("folder", FOLDERS, ids=lambda p: p.name)
def test_workbook_matches_the_saved_forecast(folder):
    _, _, weeks = read(folder)
    path = folder / "13_week_cash_forecast.xlsx"
    values, formulas = load_workbook(path, data_only=True), load_workbook(path)
    sheet = values["Range and Borrowing"]
    for i, week in weeks.iterrows():
        assert abs(sheet.cell(5 + i, 2).value - week["cash_without_new_borrowing"]) < 20
        assert abs(sheet.cell(5 + i, 6).value - week["borrowing_needed_to_date"]) < 20
        assert str(formulas["Range and Borrowing"].cell(5 + i, 2).value).startswith("=")
    assert formulas.properties.creator == "Peter Thompson"
