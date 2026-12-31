"""Choose a method for each line, score the choice fairly, and check the range.

- A method is chosen by its average error in the running total over weeks 1 to 13, because that
  is the error that reaches the cash balance.
- To score the choice fairly, each past start date only uses errors from 13-week periods that
  had already ended by then. The final choice uses all of them.

Usage: python src/score_backtest.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RECEIPTS = {"Withheld Income and Payroll Taxes", "Individual Taxes Not Withheld", "Corporate Income Taxes",
            "Customs and Excise Taxes", "Other Receipts"}
MIN_FINISHED = 5       # past periods needed before a choice or range is scored
PATHS = 5000


def load_errors(week_zero=False):
    """Error in cash terms: positive means more cash than forecast. Week 0 is the day between
    the last known statement and the start of the 13 weeks."""
    t = pd.read_csv(ROOT / "data/processed/backtest_all_methods.csv", parse_dates=["forecast_date", "week"])
    sign = np.where(t["line"].isin(RECEIPTS), 1, -1)
    t["error"] = (t["actual"] - t["forecast"]) * sign
    return t if week_zero else t[t["weeks_ahead"] >= 1]


def choose(t):
    """Method with the smallest average running-total error for each line."""
    t = t[t["method"] != "Hold Last Year"].sort_values("weeks_ahead")     # a judgment, not a candidate
    running = t.groupby(["forecast_date", "line", "method"])["error"].cumsum().abs()
    score = running.groupby([t["line"], t["method"]]).mean().unstack()
    if "Customs Refunds" in score.index:      # one-time program, set by rule and not by score
        return score, score.drop(index="Customs Refunds").idxmin(axis=1).to_dict() | {"Customs Refunds": "Run Rate"}
    return score, score.idxmin(axis=1).to_dict()


def error_matrix(t, methods, skip_customs=False):
    """One row per start date: weekly errors in total cash for weeks 1 to 13."""
    picked = t[t["method"] == t["line"].map(methods)]
    if skip_customs:
        picked = picked[picked["line"] != "Customs Refunds"]
    return picked.pivot_table(index="forecast_date", columns="weeks_ahead", values="error", aggfunc="sum")


def simulate(errors, rng, paths=PATHS):
    """Random mixes of whole past error paths. This keeps the links between weeks and lines.

    Start dates four weeks apart share most of their weeks, so 13 weeks of start dates count as
    about one independent test. With few independent tests the true spread is less certain, and
    the range is widened to allow for that (a Student t distribution).
    """
    e = np.asarray(errors)
    independent = max(len(e) * 4 / 13, 2.0)
    weights = rng.standard_normal((paths, len(e))) / np.sqrt(len(e))
    widen = np.sqrt(independent / rng.chisquare(independent, size=(paths, 1)))
    return (weights * widen) @ e


def main():
    rng = np.random.default_rng(20270104)
    t = load_errors()
    score, final = choose(t)
    dates = sorted(t["forecast_date"].unique())
    fair, base, ranges, right_low, right_low_base = [], [], [], [], []
    for start in dates:
        done = t[t["forecast_date"] <= start - pd.Timedelta(days=95)]
        if done["forecast_date"].nunique() < MIN_FINISHED:
            continue
        _, methods = choose(done)
        now = t[t["forecast_date"] == start]
        for skip in (False, True):
            mine = error_matrix(now, methods, skip).cumsum(axis=1).iloc[0]
            past = error_matrix(done, methods, skip)
            sims = simulate(past, rng).cumsum(axis=1)
            low, high = np.quantile(sims, [0.1, 0.9], axis=0)
            for week in range(1, 14):
                ranges.append((start, skip, week, mine[week], low[week - 1], high[week - 1]))
        fair.append(error_matrix(now, methods).cumsum(axis=1).iloc[0].rename(start))
        base.append(error_matrix(now, {k: "Baseline" for k in methods}).cumsum(axis=1).iloc[0].rename(start))
        flow = now[now["method"] == now["line"].map(methods)].assign(s=lambda d: np.where(d["line"].isin(RECEIPTS), 1, -1))
        actual = (flow["actual"] * flow["s"]).groupby(flow["weeks_ahead"]).sum().cumsum()
        predicted = (flow["forecast"] * flow["s"]).groupby(flow["weeks_ahead"]).sum().cumsum()
        flow_b = now[now["method"] == "Baseline"].assign(s=lambda d: np.where(d["line"].isin(RECEIPTS), 1, -1))
        predicted_b = (flow_b["forecast"] * flow_b["s"]).groupby(flow_b["weeks_ahead"]).sum().cumsum()
        right_low.append(abs(actual.idxmin() - predicted.idxmin()))
        right_low_base.append(abs(actual.idxmin() - predicted_b.idxmin()))
    fair, base = pd.DataFrame(fair), pd.DataFrame(base)
    print("Start dates scored:", len(fair), "from", fair.index.min().date(), "to", fair.index.max().date())
    print("\nAverage error in ending cash, $ billions")
    print((pd.DataFrame({"Chosen": fair[[4, 8, 13]].abs().mean(), "Baseline": base[[4, 8, 13]].abs().mean()}) / 1000).round(1).to_string())
    print("\nLowest week: exact", np.mean(np.array(right_low) == 0).round(2), "within one", np.mean(np.array(right_low) <= 1).round(2),
          "| baseline exact", np.mean(np.array(right_low_base) == 0).round(2), "within one", np.mean(np.array(right_low_base) <= 1).round(2))
    r = pd.DataFrame(ranges, columns=["start", "skip_customs", "week", "error", "low", "high"])
    r["inside"] = (r["error"] >= r["low"]) & (r["error"] <= r["high"])
    print("\n80% range held the result:", r.groupby("skip_customs")["inside"].mean().round(3).to_dict())
    print(r[r["skip_customs"]].groupby("week")["inside"].mean().round(2).to_dict())
    held = r.groupby("skip_customs")["inside"].mean()
    results = {"starts": len(fair), "first": str(fair.index.min().date()), "last": str(fair.index.max().date()),
               "chosen": {str(w): round(fair[w].abs().mean()) for w in (4, 8, 13)},
               "baseline": {str(w): round(base[w].abs().mean()) for w in (4, 8, 13)},
               "low_exact": round(float(np.mean(np.array(right_low) == 0)), 3), "low_near": round(float(np.mean(np.array(right_low) <= 1)), 3),
               "held": round(float(held[True]), 3), "held_all": round(float(held[False]), 3)}
    (ROOT / "data/processed/test_results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print("\nFinal choice by line, average running-total error in $ billions")
    table = (score / 1000).round(1)
    table.insert(0, "Chosen", pd.Series(final))
    print(table.to_string())
    pd.Series(final, name="method").rename_axis("line").to_csv(ROOT / "data/processed/chosen_methods.csv")
    print("\nCumulative error by start date, week 13, $ billions")
    print((pd.DataFrame({"Chosen": fair[13], "Baseline": base[13]}) / 1000).round(0).T.to_string())


if __name__ == "__main__":
    main()
