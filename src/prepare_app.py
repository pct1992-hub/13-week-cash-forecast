"""Point the app at one saved forecast, and write the two small files it needs.

Usage: python src/prepare_app.py draft-2026-12-29

The app never trains a model. This script does the slow work once:
- past_errors.csv: how far off total cash was in each past test, used to draw the range.
- weeks_after.csv: the same methods run four weeks past April 2, so the app can pay something early.
- current.json: which saved forecast the app shows.
It stops if the results do not match the saved forecast exactly.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from backtest import BORROWING, forecast_line, load_daily
from make_forecast import END, START
from payment_calendar import business_days
from score_backtest import PATHS, load_errors

ROOT = Path(__file__).resolve().parents[1]
SEED = 20270104      # the same as in make_forecast.py, so the range matches the saved one
EXTRA_WEEKS = 4


def weeks_after(facts, saved):
    """Forecast each line with its saved method, four weeks further than the saved forecast."""
    daily = load_daily().drop(columns=BORROWING)
    daily = daily[daily.index <= facts["data_through"]]
    target = business_days(daily.index[-1] + pd.Timedelta(days=1), END + pd.Timedelta(weeks=EXTRA_WEEKS))
    columns = {}
    for line, method in facts["methods"].items():
        kind = method if method == "Hold Last Year" else method.split(",")[0]
        columns[line] = forecast_line(daily[line], target, line, kind)[method]
    table = pd.DataFrame(columns).round()
    gap = (table.loc[START:END] - saved).abs().max().max()
    assert gap == 0, f"The rerun differs from the saved forecast by {gap:,.0f} million"
    return table[table.index > END]


def past_errors(facts):
    """One row per past test: the error in total cash for week 0 and weeks 1 to 13."""
    t = load_errors(week_zero=True)
    picked = t[(t["method"] == t["line"].map(facts["methods"])) & (t["line"] != "Customs Refunds")]
    return picked.pivot_table(index="forecast_date", columns="weeks_ahead", values="error", aggfunc="sum").reindex(columns=range(14)).fillna(0.0)


def main():
    label = sys.argv[1]
    folder = ROOT / "forecasts" / label
    facts = json.loads((folder / "facts.json").read_text())
    saved = pd.read_csv(folder / "forecast.csv", parse_dates=["week"]).pivot(index="week", columns="line", values="amount")
    out = ROOT / "app/data"
    out.mkdir(parents=True, exist_ok=True)

    after = weeks_after(facts, saved)
    after.rename_axis("week").reset_index().melt("week", var_name="line", value_name="amount").astype({"amount": int}).to_csv(out / "weeks_after.csv", index=False)
    past_errors(facts).round(3).to_csv(out / "past_errors.csv")
    (out / "current.json").write_text(json.dumps({"label": label, "paths": PATHS, "seed": SEED}, indent=2) + "\n", encoding="utf-8")

    # Check that the app gives the same range and borrowing as the saved forecast.
    sys.path.insert(0, str(ROOT / "app"))
    from planner import Assumptions, load_forecast, solve
    result = solve(load_forecast(), Assumptions())
    summary = pd.read_csv(folder / "weekly_summary.csv")
    for mine, column in ((result.closing, "cash_without_new_borrowing"), (result.low, "lower_80"), (result.high, "upper_80"),
                         (result.needed, "borrowing_needed_to_date")):
        gap = np.abs(mine - summary[column].to_numpy()).max()
        assert gap < 16 * 13 * 0.5, f"{column} differs from the saved forecast by {gap:,.0f} million"
    print("The app now shows", label)


if __name__ == "__main__":
    main()
