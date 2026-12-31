"""Test every method the way it would be used.

Stand at the start of a past 13-week period with data through the Thursday before, forecast the
Friday in between plus the 13 weeks, and compare with what happened. Start dates are four weeks
apart, from January 2024 to September 2026.

Usage: python src/backtest.py ["Baseline" | "Calendar" | "Boosted Trees" | "ARIMA" | "Run Rate"]
"""
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

from forecast_models import baseline, boosted_model, calendar_model, recent_growth, week_of, weekly_time_series
from payment_calendar import business_days

ROOT = Path(__file__).resolve().parents[1]
RECENT = pd.Timestamp("2022-10-01")
LONGER = pd.Timestamp("2015-01-01")
RELIEF = pd.date_range("2020-03-01", "2021-12-31")            # relief payments
SHUTDOWN = pd.date_range("2025-10-01", "2025-11-30")          # 43-day shutdown and catch-up
SHUTDOWN_LINES = {"Payroll and Employee Benefits", "Defense Vendor Payments", "Other Payments",
                  "Medicaid and Other HHS Programs"}
BORROWING = ["Debt Issued", "Debt Repaid"]


def load_daily():
    data = pd.read_csv(ROOT / "data/processed/daily_line.csv", parse_dates=["record_date"])
    return data.pivot(index="record_date", columns="line_name", values="amount").fillna(0.0)


def dropped_days(line):
    return RELIEF.union(SHUTDOWN) if line in SHUTDOWN_LINES else RELIEF


def customs_run_rate(y, target):
    """Tariff refunds are a one-time program, so use the average of the last eight weeks."""
    return pd.Series(y.iloc[-40:].mean(), index=target)


def forecast_line(y, target, line, only=None):
    """Every method's weekly forecast for one line, or just one kind. Returns {method: weekly series}."""
    weeks = week_of(target)
    drop = dropped_days(line)
    daily = {}
    if only in (None, "Baseline"):
        daily["Baseline"] = baseline(y, target, line)
    for label, start in (("Recent", RECENT), ("Longer", LONGER)):
        if only in (None, "Calendar"):
            daily[f"Calendar, {label}"] = calendar_model(y, target, line, start, drop)
        if only in (None, "Boosted Trees"):
            daily[f"Boosted Trees, {label}"] = boosted_model(y, target, line, start, drop)
    if line == "Customs Refunds" and only in (None, "Run Rate"):
        daily["Run Rate"] = customs_run_rate(y, target)
    if line == "Tax Refunds" and only in (None, "Hold Last Year"):
        daily["Hold Last Year"] = baseline(y, target, line) / recent_growth(y)
    out = {k: v.groupby(weeks).sum() for k, v in daily.items()}
    if only in (None, "ARIMA"):
        out["ARIMA, Recent"] = weekly_time_series(y, target, line, RECENT, drop)
    return out


def run_one(job):
    start, line, y, actual, target, only = job
    weekly_actual = actual.groupby(week_of(actual.index)).sum()
    rows = []
    bridge = week_of([target[0]])[0]
    for method, forecast in forecast_line(y, target, line, only).items():
        for week, value in forecast.items():
            ahead = int((week - start).days // 7) + 1
            if ahead < 1:       # the bridge Friday: compare that day only
                if method.startswith("ARIMA"):
                    continue
            if ahead > 13:
                continue
            rows.append((start, line, method, ahead, week, value, weekly_actual.get(week, 0.0)))
    return rows


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else None
    began = time.time()
    daily = load_daily()
    lines = [c for c in daily if c not in BORROWING]
    starts = pd.date_range("2024-01-08", "2026-09-28", freq="28D")
    jobs = []
    for start in starts:
        known = daily[daily.index <= start - pd.Timedelta(days=4)]
        target = business_days(start - pd.Timedelta(days=3), start + pd.Timedelta(days=90))
        actual = daily.reindex(target).fillna(0.0)
        for line in lines:
            jobs.append((start, line, known[line], actual[line], target, only))
    with Pool(4) as pool:
        results = pool.map(run_one, jobs, chunksize=4)
    table = pd.DataFrame([r for rows in results for r in rows],
                         columns=["forecast_date", "line", "method", "weeks_ahead", "week", "forecast", "actual"])
    path = ROOT / "data/processed/backtest_all_methods.csv"
    if only:       # refresh one kind of method and keep the rest
        old = pd.read_csv(path, parse_dates=["forecast_date", "week"])
        table = pd.concat([old[~old["method"].str.startswith(only)], table], ignore_index=True)
    table.to_csv(path, index=False)
    print(len(starts), "start dates,", len(table), "rows,", round(time.time() - began), "seconds")


if __name__ == "__main__":
    main()
