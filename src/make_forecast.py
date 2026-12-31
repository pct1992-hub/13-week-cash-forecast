"""Forecast the 13 weeks from January 4 to April 2, 2027.

Usage: python src/make_forecast.py --opening 850000 --label draft
--opening is cash at the start of January 4, in millions. Amounts are in millions of dollars.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from backtest import BORROWING, forecast_line, load_daily
from payment_calendar import build_events, business_days
from score_backtest import PATHS, RECEIPTS, choose, load_errors

ROOT = Path(__file__).resolve().parents[1]
START, END = pd.Timestamp("2027-01-04"), pd.Timestamp("2027-04-02")
MINIMUM, FLOOR, CONFIDENCE = 850_000, 150_000, 0.90


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--opening", type=float, required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--refunds", choices=["hold", "model"], default="hold",
                        help="hold: repeat last year's tax refunds. model: use the best-scoring model.")
    args = parser.parse_args()
    out = ROOT / "forecasts" / args.label
    out.mkdir(parents=True, exist_ok=True)

    daily = load_daily().drop(columns=BORROWING)
    last_known = daily.index[-1]
    target = business_days(last_known + pd.Timedelta(days=1), END)
    errors = load_errors(week_zero=True)
    _, methods = choose(errors[errors["weeks_ahead"] >= 1])
    if args.refunds == "hold":      # the 2026 jump came with a new tax law, so do not grow it again
        methods["Tax Refunds"] = "Hold Last Year"
    weeks = pd.date_range(START, periods=13, freq="7D")

    lines = sorted(daily, key=lambda c: (c not in RECEIPTS, c))
    forecast, bridge = {}, {}
    for line in lines:
        weekly = forecast_line(daily[line], target, line)[methods[line]]
        forecast[line] = weekly.reindex(weeks).to_numpy()
        bridge[line] = weekly[weekly.index < START].sum()
    table = pd.DataFrame(forecast, index=weeks).T
    sign = pd.Series({c: 1 if c in RECEIPTS else -1 for c in lines})
    net = table.mul(sign, axis=0).sum()

    # Past errors as start date x line x week, week 0 being the day between data and start.
    picked = errors[errors["method"] == errors["line"].map(methods)]
    cube = np.stack([picked[picked["line"] == c].pivot(index="forecast_date", columns="weeks_ahead", values="error")
                     .reindex(columns=range(14)).fillna(0.0).to_numpy() for c in lines], axis=1)
    cube[:, lines.index("Customs Refunds"), :] = 0.0     # one-time program: left out of the range
    rng = np.random.default_rng(20270104)
    independent = len(cube) * 4 / 13
    weights = rng.standard_normal((PATHS, len(cube))) / np.sqrt(len(cube))
    weights *= np.sqrt(independent / rng.chisquare(independent, size=(PATHS, 1)))
    sims = np.einsum("po,olw->plw", weights, cube)
    cash = args.opening + net.cumsum().to_numpy()
    paths = cash + sims.sum(axis=1).cumsum(axis=1)[:, 1:]

    rows = []
    for i, line in enumerate(lines):
        swing = np.quantile(sims[:, i, 1:], [0.1, 0.9], axis=0)
        if line not in RECEIPTS:
            swing = -swing[::-1]
        for w, week in enumerate(weeks):
            amount = table.loc[line, week]
            rows.append((START.date(), week.date(), line, "Receipts" if line in RECEIPTS else "Payments",
                         round(amount), round(amount + swing[0, w]), round(amount + swing[1, w]), methods[line]))
    pd.DataFrame(rows, columns=["forecast_date", "week", "line", "section", "amount", "lower_80", "upper_80", "method"]).to_csv(out / "forecast.csv", index=False)

    percentiles = [5, 10, 25, 50, 75, 90, 95]
    pd.DataFrame([(week.date(), p, round(v)) for w, week in enumerate(weeks)
                  for p, v in zip(percentiles, np.percentile(paths[:, w], percentiles))],
                 columns=["week", "percentile", "cash_balance"]).to_csv(out / "cash_paths.csv", index=False)

    # Borrowing needed so far by each week, at the chosen confidence, then new borrowing by week.
    needed = np.maximum.accumulate(np.maximum(0, MINIMUM - np.quantile(paths, 1 - CONFIDENCE, axis=0)))
    needed_middle = np.maximum.accumulate(np.maximum(0, MINIMUM - cash))
    summary = pd.DataFrame({
        "week": weeks.date, "cash_in": table.loc[[c for c in lines if c in RECEIPTS]].sum().round().to_numpy(),
        "cash_out": table.loc[[c for c in lines if c not in RECEIPTS]].sum().round().to_numpy(),
        "net_operating_cash_flow": net.round().to_numpy(), "cash_without_new_borrowing": cash.round(),
        "lower_80": np.quantile(paths, 0.1, axis=0).round(), "upper_80": np.quantile(paths, 0.9, axis=0).round(),
        "chance_below_minimum": (paths < MINIMUM).mean(axis=0).round(3),
        "chance_below_floor": (paths < FLOOR).mean(axis=0).round(3),
        "borrowing_needed_to_date": needed.round(), "new_borrowing_this_week": np.diff(needed, prepend=0).round(),
        "borrowing_needed_middle_case": needed_middle.round()})
    summary.to_csv(out / "weekly_summary.csv", index=False)
    events = build_events(2027, 2027)
    events[(events["date"] >= START) & (events["date"] <= END)].to_csv(out / "calendar.csv", index=False)
    lowest = paths.argmin(axis=1)
    facts = {"label": args.label, "data_through": str(last_known.date()), "opening_cash": args.opening,
             "bridge_days_net_operating_cash_flow": round(sum(bridge[c] * sign[c] for c in lines)),
             "bridge_by_line": {c: round(bridge[c]) for c in lines},
             "lowest_week": str(weeks[cash.argmin()].date()), "lowest_cash": round(cash.min()),
             "chance_lowest_is_that_week": round(float((lowest == cash.argmin()).mean()), 3),
             "chance_ever_below_floor": round(float((paths.min(axis=1) < FLOOR).mean()), 4),
             "refunds": args.refunds, "minimum": MINIMUM, "confidence": CONFIDENCE, "methods": methods}
    (out / "facts.json").write_text(json.dumps(facts, indent=2) + "\n", encoding="utf-8")

    pd.set_option("display.width", 250)
    show = (table / 1000).round(1)
    show.columns = [c.strftime("%m-%d") for c in show]
    show["Total"] = show.sum(axis=1).round(0)
    print(show.to_string())
    print((summary.set_index("week").drop(columns=["chance_below_minimum", "chance_below_floor"]) / 1000).round(1).to_string())
    print(summary[["week", "chance_below_minimum", "chance_below_floor"]].T.to_string())
    print(json.dumps({k: v for k, v in facts.items() if k != "methods"}, indent=1))


if __name__ == "__main__":
    main()
