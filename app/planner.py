"""The arithmetic behind the app. No models are trained here and nothing is downloaded.

Amounts are in millions of dollars. Weeks run Monday to Friday, numbered 0 to 12.
"""
import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WEEKS = 13
FLOOR = 150_000               # the rough minimum in the Treasury's 2015 cash policy
MINIMUM, CONFIDENCE = 850_000, 90
TREASURY_PLAN = 800_000       # January to March 2027, announced November 2, 2026
RECEIPTS = ["Withheld Income and Payroll Taxes", "Individual Taxes Not Withheld", "Corporate Income Taxes",
            "Customs and Excise Taxes", "Other Receipts"]
PAYMENTS = ["Social Security and SSI", "Medicare", "Medicaid and Other HHS Programs", "Interest on Treasury Securities",
            "Payroll and Employee Benefits", "Defense Vendor Payments", "Veterans Programs", "Tax Refunds",
            "Customs Refunds", "Unclassified Payments", "Other Payments"]
LINES = RECEIPTS + PAYMENTS
SIGN = np.array([1] * len(RECEIPTS) + [-1] * len(PAYMENTS))


@dataclass
class Forecast:
    label: str
    facts: dict
    weeks: pd.DatetimeIndex
    lines: np.ndarray         # 16 lines by 17 weeks: the 13 saved weeks, then 4 more for paying early
    drift: np.ndarray         # simulated paths by 13 weeks: how far cash may drift from the forecast

    @property
    def status(self):
        return self.label.split("-")[0].title()          # Draft, Preliminary, or Final

    @property
    def made_on(self):
        return pd.Timestamp("-".join(self.label.split("-")[1:4]))

    @property
    def data_through(self):
        return pd.Timestamp(self.facts["data_through"])


@dataclass
class Assumptions:
    percent: dict = field(default_factory=dict)      # line: percent change
    moves: dict = field(default_factory=dict)        # line: (weeks, percent that moves). Negative weeks are earlier.
    items: list = field(default_factory=list)        # (amount, week number). Negative amounts are cash out.
    borrowing: np.ndarray = field(default_factory=lambda: np.zeros(WEEKS))
    borrowing_name: str = "None"
    minimum: float = MINIMUM
    confidence: int = CONFIDENCE


@dataclass
class Result:
    lines: np.ndarray         # 16 lines by 13 weeks
    items_in: np.ndarray
    items_out: np.ndarray
    net: np.ndarray
    borrowing: np.ndarray
    opening: np.ndarray
    closing: np.ndarray
    low: np.ndarray           # 80% range
    high: np.ndarray
    safe: np.ndarray          # cash stays above this with the chosen confidence
    needed: np.ndarray        # borrowing needed to date, on top of any borrowing entered
    chance_minimum: float     # chance that at least one week closes below
    chance_floor: float

    @property
    def lowest(self):
        return int(self.closing.argmin())


def load_forecast():
    data = ROOT / "app/data"
    current = json.loads((data / "current.json").read_text())
    folder = ROOT / "forecasts" / current["label"]
    facts = json.loads((folder / "facts.json").read_text())
    saved = pd.read_csv(folder / "forecast.csv", parse_dates=["week"])
    after = pd.read_csv(data / "weeks_after.csv", parse_dates=["week"])
    table = pd.concat([saved, after]).pivot(index="line", columns="week", values="amount").loc[LINES]
    errors = pd.read_csv(data / "past_errors.csv", index_col="forecast_date").to_numpy()
    return Forecast(current["label"], facts, table.columns[:WEEKS], table.to_numpy(float),
                    simulate(errors, current["paths"], current["seed"]))


def simulate(errors, paths, seed):
    """Random mixes of whole past error paths, as in src/make_forecast.py.

    Whole paths keep the links between weeks. The past tests overlap, so they count as fewer
    independent tests, and the range is widened to allow for that.
    """
    rng = np.random.default_rng(seed)
    independent = len(errors) * 4 / 13
    weights = rng.standard_normal((paths, len(errors))) / np.sqrt(len(errors))
    weights *= np.sqrt(independent / rng.chisquare(independent, size=(paths, 1)))
    return (weights @ errors).cumsum(axis=1)[:, 1:]


def move(amounts, weeks, share):
    """Move part of a line by whole weeks. Takes 17 weeks and returns 13.

    Earlier: nothing can move before the first week. Later: cash moved past the last week leaves the table.
    """
    moved = amounts * share / 100
    out = (amounts - moved)[:WEEKS].copy()
    for week, amount in enumerate(moved):
        new = max(week + weeks, 0)
        if new < WEEKS and (week < WEEKS or weeks < 0):
            out[new] += amount
    return out


def solve(forecast, a):
    lines = np.empty((len(LINES), WEEKS))
    for i, name in enumerate(LINES):
        amounts = forecast.lines[i] * (1 + a.percent.get(name, 0) / 100)
        lines[i] = move(amounts, *a.moves.get(name, (0, 0)))
    items_in, items_out = np.zeros(WEEKS), np.zeros(WEEKS)
    for amount, week in a.items:
        (items_in if amount > 0 else items_out)[week] += abs(amount)
    net = SIGN @ lines + items_in - items_out
    borrowing = np.asarray(a.borrowing, float)
    closing = forecast.facts["opening_cash"] + (net + borrowing).cumsum()
    opening = np.concatenate([[forecast.facts["opening_cash"]], closing[:-1]])
    paths = closing + forecast.drift
    low, high = np.quantile(paths, [0.1, 0.9], axis=0)
    safe = np.quantile(paths, 1 - a.confidence / 100, axis=0)
    needed = np.maximum.accumulate(np.maximum(0, a.minimum - safe))
    worst = paths.min(axis=1)
    return Result(lines, items_in, items_out, net, borrowing, opening, closing, low, high, safe, needed,
                  float((worst < a.minimum).mean()), float((worst < FLOOR).mean()))


def bridge(base, mine, week):
    """What moved closing cash between two results by the end of one week. The parts add up exactly."""
    upto = slice(0, week + 1)
    parts = [(name, SIGN[i] * (mine.lines[i, upto] - base.lines[i, upto]).sum()) for i, name in enumerate(LINES)]
    parts += [("One-Time Cash In", mine.items_in[upto].sum()), ("One-Time Cash Out", -mine.items_out[upto].sum()),
              ("New Borrowing", (mine.borrowing[upto] - base.borrowing[upto]).sum())]
    return [(name, amount) for name, amount in parts if abs(amount) >= 0.5]


def money(millions, places=0):
    """12345 becomes $12 billion. Trillions keep two decimals."""
    sign, size = "-" if millions < 0 else "", abs(millions) / 1000
    if size >= 999.5:
        return f"{sign}${size / 1000:,.2f} trillion"
    places = max(places, 1) if 0 < size < 9.95 else places
    text = f"{size:,.{places}f}".removesuffix(".0")
    return f"{'' if float(text) == 0 else sign}${text} billion"


def chance(p):
    return "More than 99%" if p > 0.99 else "Less than 1%" if p < 0.01 else f"{p:.0%}"


def day(date, year=False):
    date = pd.Timestamp(date)
    return f"{date:%B} {date.day}" + (f", {date.year}" if year else "")


def describe(a, weeks):
    """Every change from the base case, one plain sentence each."""
    out = []
    for name in LINES:
        p = a.percent.get(name, 0)
        if p:
            out.append(f"{name}: {'up' if p > 0 else 'down'} {abs(p):g}%.")
        n, share = a.moves.get(name, (0, 0))
        if n and share:
            out.append(f"{name}: {share:g}% moves {abs(n)} week{'s' if abs(n) > 1 else ''} {'later' if n > 0 else 'earlier'}.")
    for amount, week in a.items:
        if amount:
            out.append(f"One-time cash {'in' if amount > 0 else 'out'}: {money(abs(amount), 1)} in the week of {day(weeks[week])}.")
    if np.any(a.borrowing):
        out.append(f"New borrowing: {money(np.sum(a.borrowing), 1)} in total" + (", from the Treasury's published plan." if a.borrowing_name == "Treasury's Plan" else ", entered by week."))
    if a.minimum != MINIMUM:
        out.append(f"Minimum cash balance: {money(a.minimum)}, instead of {money(MINIMUM)}.")
    if a.confidence != CONFIDENCE:
        out.append(f"Chance of staying above the minimum: {a.confidence}%, instead of {CONFIDENCE}%.")
    return out
