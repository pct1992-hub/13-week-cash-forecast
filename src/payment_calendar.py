"""Payment calendar: the known dates that move cash, and features built from them.

Rules were checked against the daily data. The main ones:
- Payments due on the 1st (veterans benefits, SSI, military retirement) move earlier when the
  1st is a weekend or holiday.
- Medicare Advantage and drug plan payments follow the same rule, except in January, when they
  are paid on the first business day of the year.
- Social Security due on the 3rd moves earlier. The other payments fall on the second, third,
  and fourth Wednesdays.
- Interest and tax dates that fall on a weekend or holiday move later.
"""
import numpy as np
import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar

def bank_holidays(start="2004-01-01", end="2028-12-31"):
    """Federal holidays as the Federal Reserve keeps them. The Fed stays open on the Friday
    before a holiday that falls on a Saturday, and Treasury publishes a statement that day."""
    fixed = {(1, 1), (6, 19), (7, 4), (11, 11), (12, 25)}
    days = USFederalHolidayCalendar().holidays(start, end)
    return {d for d in days
            if not (d.day_of_week == 4 and ((d + pd.Timedelta(days=1)).month, (d + pd.Timedelta(days=1)).day) in fixed)}


HOLIDAYS = bank_holidays()


def is_business_day(day):
    return day.day_of_week < 5 and day not in HOLIDAYS


def on_or_before(day):
    while not is_business_day(day):
        day -= pd.Timedelta(days=1)
    return day


def on_or_after(day):
    while not is_business_day(day):
        day += pd.Timedelta(days=1)
    return day


def business_days(start, end):
    return pd.DatetimeIndex([d for d in pd.date_range(start, end) if is_business_day(d)])


def nth_wednesday(year, month, n):
    first = pd.Timestamp(year, month, 1)
    return first + pd.Timedelta(days=(2 - first.day_of_week) % 7 + 7 * (n - 1))


def season_open(year):
    """Last Monday of January, close to the usual start of tax filing season."""
    day = pd.Timestamp(year, 1, 31)
    return day - pd.Timedelta(days=day.day_of_week)


def build_events(start_year, end_year):
    """One row per event: date paid, event name, month it was due, main line affected."""
    rows = []

    def add(date, event, year, month, line):
        rows.append((date, event, f"{year}-{month:02d}", line))

    for year in range(start_year, end_year + 1):
        for month in range(1, 13):
            first = pd.Timestamp(year, month, 1)
            fifteenth = pd.Timestamp(year, month, 15)
            last = first + pd.offsets.MonthEnd(0)
            add(on_or_before(first), "Benefits Due on the 1st", year, month, "Veterans Programs")
            plan_day = on_or_after(first) if month == 1 else on_or_before(first)
            add(plan_day, "Medicare Plan Payments", year, month, "Medicare")
            add(on_or_after(first), "Federal Retirement Payments", year, month, "Payroll and Employee Benefits")
            add(on_or_before(pd.Timestamp(year, month, 3)), "Social Security Due on the 3rd", year, month, "Social Security and SSI")
            for n, name in ((2, "Second"), (3, "Third"), (4, "Fourth")):
                add(on_or_before(nth_wednesday(year, month, n)), f"Social Security {name} Wednesday", year, month, "Social Security and SSI")
            add(on_or_before(fifteenth), "Military Pay Due on the 15th", year, month, "Payroll and Employee Benefits")
            add(on_or_after(fifteenth), "Interest Due on the 15th", year, month, "Interest on Treasury Securities")
            add(on_or_after(last), "Interest Due at Month End", year, month, "Interest on Treasury Securities")
            if month in (1, 4, 6, 9):
                add(on_or_after(fifteenth), "Estimated Individual Tax Due", year, month, "Individual Taxes Not Withheld")
            if month in (3, 4, 6, 9, 12):
                add(on_or_after(fifteenth), "Corporate Tax Due", year, month, "Corporate Income Taxes")
        add(on_or_after(season_open(year)), "Expected Start of Tax Filing Season", year, 1, "Tax Refunds")
    events = pd.DataFrame(rows, columns=["date", "event", "month_due", "line_affected"])
    return events.sort_values(["date", "event"]).reset_index(drop=True)


def build_features(days):
    """Calendar features for each business day. Everything here is known years ahead."""
    days = pd.DatetimeIndex(days)
    events = build_events(days.min().year - 1, days.max().year + 1)
    f = pd.DataFrame(index=days)
    f["weekday"] = days.day_of_week
    f["month"] = days.month
    f["day"] = days.day
    f["day_of_year"] = days.day_of_year
    f["payday_phase"] = (days - pd.Timestamp("2022-01-03")).days % 14
    all_days = business_days(days.min() - pd.Timedelta(days=45), days.max() + pd.Timedelta(days=45))
    month_key = all_days.to_period("M")
    position = pd.Series(1, index=all_days)
    from_start = position.groupby(month_key).cumsum()
    from_end = position[::-1].groupby(month_key[::-1]).cumsum()[::-1]
    f["from_start"] = from_start.reindex(days).fillna(0).astype(int)
    f["from_end"] = from_end.reindex(days).fillna(0).astype(int)
    previous = pd.Series(all_days, index=all_days).shift(1).reindex(days)
    f["gap"] = np.minimum((days - pd.DatetimeIndex(previous)).days, 5)
    for name, group in events.groupby("event"):
        f["event: " + name] = days.isin(group["date"]).astype(int)
    f["quarterly_interest"] = ((f["event: Interest Due on the 15th"] == 1) & days.month.isin([2, 5, 8, 11])).astype(int)
    # Distance in business days from the nearest individual and corporate tax dates.
    order = pd.Series(np.arange(len(all_days)), index=all_days)
    for label, name in (("individual_tax", "Estimated Individual Tax Due"), ("corporate_tax", "Corporate Tax Due")):
        dates = events.loc[events["event"] == name, "date"]
        spots = order.reindex(dates).dropna().to_numpy()
        here = order.reindex(days).to_numpy(dtype=float)
        if len(spots):
            gaps = here[:, None] - spots[None, :]
            nearest = gaps[np.arange(len(here)), np.abs(gaps).argmin(axis=1)]
        else:
            nearest = np.full(len(here), 99.0)
        f[label] = np.where(np.isnan(nearest), 99, np.clip(nearest, -12, 12)).astype(int)
    opens = pd.DatetimeIndex([season_open(y) for y in days.year])
    week = ((days - opens).days // 7)
    f["season_week"] = np.where((week >= 0) & (week <= 20), week, -1)
    return f
