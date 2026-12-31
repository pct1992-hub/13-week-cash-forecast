"""Baseline and three model types. Each forecasts daily or weekly cash for one line.

Every model works on cash relative to its own recent level, so growth over the years does not
hide the calendar pattern. The level is the average daily amount over a year of history.
"""
import warnings

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from statsmodels.tsa.arima.model import ARIMA

from payment_calendar import build_events, build_features

LAG = 45          # days between the level window and the day being modeled
YEAR = 364
HALF_LIFE = 730   # days: recent history counts more


def level_series(y, days):
    """Average daily amount over the year ending LAG days before each day."""
    running = y.rolling("364D").mean()
    lookup = pd.DatetimeIndex(days) - pd.Timedelta(days=LAG)
    return running.reindex(running.index.union(lookup)).ffill().reindex(lookup).to_numpy()


def week_of(days):
    days = pd.DatetimeIndex(days)
    return days - pd.to_timedelta(days.day_of_week, unit="D")


LINE_EVENTS = {
    "Veterans Programs": ["Benefits Due on the 1st"],
    "Medicare": ["Medicare Plan Payments"],
    "Payroll and Employee Benefits": ["Benefits Due on the 1st", "Federal Retirement Payments", "Military Pay Due on the 15th"],
    "Social Security and SSI": ["Benefits Due on the 1st", "Social Security Due on the 3rd", "Social Security Second Wednesday",
                                "Social Security Third Wednesday", "Social Security Fourth Wednesday"],
    "Interest on Treasury Securities": ["Interest Due on the 15th", "Interest Due at Month End"],
    "Individual Taxes Not Withheld": ["Estimated Individual Tax Due"],
    "Corporate Income Taxes": ["Corporate Tax Due"],
}


EVENT_LINES = {"Veterans Programs", "Medicare", "Payroll and Employee Benefits", "Social Security and SSI",
               "Interest on Treasury Securities"}


def recent_growth(y):
    """Last 26 weeks against the same 26 weeks a year earlier, held between -15% and +15%."""
    recent = y.iloc[-130:].sum()
    first, last = y.index[-130] - pd.Timedelta(days=YEAR), y.index[-1] - pd.Timedelta(days=YEAR)
    prior = y[(y.index >= first) & (y.index <= last)].sum()
    return float(np.clip(recent / prior, 0.85, 1.15)) if prior > 0 else 1.0


def baseline(y, target, line):
    """Same day last year, matched on the calendar and scaled by recent growth.

    A day with a known payment uses the day that same payment was made last year. Every other
    day uses the same weekday 52 weeks earlier, skipping days that held a known payment.
    """
    events = build_events(target[0].year - 2, target[-1].year + 1)
    events = events[events["event"].isin(LINE_EVENTS.get(line, []))]
    event_days = set(events["date"])
    paid_on = {(e.event, e.month_due): e.date for e in events.itertuples()}
    ordinary = y[~y.index.isin(event_days)]
    values = []
    for day in target:
        today = events[events["date"] == day]
        if len(today):
            sources = set()
            for e in today.itertuples():
                year, month = e.month_due.split("-")
                sources.add(paid_on[(e.event, f"{int(year) - 1}-{month}")])
            values.append(sum(y.get(d, 0.0) for d in sources))
        else:
            spot = ordinary.index.get_indexer([day - pd.Timedelta(days=YEAR)], method="nearest")[0]
            values.append(ordinary.iloc[spot])
    return pd.Series(values, index=target) * recent_growth(y)


def design(features, line):
    """Turn calendar features into yes or no columns for the calendar regression."""
    if line in EVENT_LINES:
        # These lines are paid on known dates. Position in the month would only blur the dates.
        angle = 2 * np.pi * features["day_of_year"] / 365.25
        parts = [pd.get_dummies(features["weekday"], prefix="weekday"),
                 pd.get_dummies(features["gap"], prefix="gap"),
                 features[["event: " + e for e in LINE_EVENTS[line]]],
                 pd.DataFrame({"wave_s": np.sin(angle), "wave_c": np.cos(angle)}, index=features.index)]
        if line == "Payroll and Employee Benefits":
            parts.append(pd.get_dummies(features["payday_phase"], prefix="phase"))
        if line == "Interest on Treasury Securities":
            for name in ("event: Interest Due on the 15th", "event: Interest Due at Month End"):
                parts.append(pd.get_dummies(features["month"], prefix=name).mul(features[name], axis=0))
        return pd.concat(parts, axis=1).astype(float)
    parts = [pd.get_dummies(features["weekday"], prefix="weekday"),
             pd.get_dummies(features["from_start"].clip(upper=20), prefix="start"),
             pd.get_dummies(features["from_end"].clip(upper=6), prefix="end"),
             pd.get_dummies(features["gap"], prefix="gap"),
             pd.get_dummies(features["month"], prefix="month"),
             features[[c for c in features if c.startswith("event:")] + ["quarterly_interest"]]]
    angle = 2 * np.pi * features["day_of_year"] / 365.25
    parts.append(pd.DataFrame({f"wave{k}{n}": fn(k * angle) for k in (1, 2, 3)
                               for n, fn in (("s", np.sin), ("c", np.cos))}, index=features.index))
    if line in ("Individual Taxes Not Withheld", "Other Receipts"):
        parts.append(pd.get_dummies(features["month"].astype(str) + "_" + features["individual_tax"].astype(str), prefix="itax"))
    if line == "Corporate Income Taxes":
        parts.append(pd.get_dummies(features["month"].astype(str) + "_" + features["corporate_tax"].astype(str), prefix="ctax"))
    if line == "Tax Refunds":
        wednesday = np.where(features["weekday"] == 2, "wed", "other")
        parts.append(pd.get_dummies(features["season_week"].astype(str) + "_" + wednesday, prefix="season"))
    if line == "Withheld Income and Payroll Taxes":
        parts.append(pd.get_dummies(features["day"].astype(str), prefix="day"))
        parts.append(pd.get_dummies(features["weekday"].astype(str) + "_" + features["day"].isin([1, 2, 3, 15, 16, 17, 18]).astype(str), prefix="payday"))
    return pd.concat(parts, axis=1).astype(float)


def training_rows(y, start, drop):
    rows = y[(y.index >= start) & ~y.index.isin(drop)]
    level = level_series(y, rows.index)
    keep = np.isfinite(level) & (np.abs(level) > 1e-9)
    return rows[keep], level[keep]


def target_level(y):
    return y[y.index > y.index[-1] - pd.Timedelta(days=YEAR)].mean()




def calendar_model(y, target, line, start, drop):
    rows, level = training_rows(y, start, drop)
    both = design(build_features(rows.index.append(pd.DatetimeIndex(target))), line)
    x, x_target = both.iloc[:len(rows)], both.iloc[len(rows):]
    age = (rows.index[-1] - rows.index).days.to_numpy()
    strength = 0.1 if line in EVENT_LINES else 1.0
    model = Ridge(alpha=strength).fit(x, rows / level, sample_weight=0.5 ** (age / HALF_LIFE))
    return pd.Series(np.maximum(model.predict(x_target), 0) * target_level(y), index=target)


def boosted_model(y, target, line, start, drop):
    rows, level = training_rows(y, start, drop)
    x, x_target = build_features(rows.index), build_features(target)
    age = (rows.index[-1] - rows.index).days.to_numpy()
    model = lgb.LGBMRegressor(n_estimators=250, learning_rate=0.05, num_leaves=15, min_child_samples=8,
                              subsample=0.8, subsample_freq=1, colsample_bytree=0.7, random_state=7,
                              n_jobs=1, verbose=-1)
    names = [f"f{i}" for i in range(x.shape[1])]
    model.fit(x.set_axis(names, axis=1), rows / level, sample_weight=0.5 ** (age / HALF_LIFE))
    return pd.Series(model.predict(x_target.set_axis(names, axis=1)) * target_level(y), index=target)


def weekly_time_series(y, target, line, start, drop):
    """ARIMA on weekly totals with yearly waves and the number of business days. Returns weekly."""
    rows, level = training_rows(y, start, [])
    ratio = (rows / level)
    weekly = ratio.groupby(week_of(ratio.index)).sum()
    count = ratio.groupby(week_of(ratio.index)).size()
    weekly = weekly[count.index >= weekly.index[0]]
    last_full = week_of([y.index[-1]])[0]
    weekly, count = weekly[weekly.index < last_full], count[count.index < last_full]
    weeks_ahead = pd.date_range(last_full, week_of([target[-1]])[0], freq="7D")
    days_ahead = pd.Series(1, index=target).groupby(week_of(target)).sum().reindex(weeks_ahead).fillna(5)

    def regressors(weeks, business):
        angle = 2 * np.pi * pd.DatetimeIndex(weeks).day_of_year / 365.25
        columns = {f"{n}{k}": fn(k * angle) for k in range(1, 7) for n, fn in (("s", np.sin), ("c", np.cos))}
        return np.column_stack([np.asarray(business, dtype=float)] + list(columns.values()))

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fit = ARIMA(weekly.to_numpy(), exog=regressors(weekly.index, count), order=(1, 0, 0)).fit()
        ahead = fit.forecast(len(weeks_ahead), exog=regressors(weeks_ahead, days_ahead))
    return pd.Series(np.asarray(ahead) * target_level(y), index=weeks_ahead)
