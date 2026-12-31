"""The baseline, the choice of method, and the range."""
import numpy as np
import pandas as pd

from backtest import load_daily
from forecast_models import baseline, recent_growth, week_of
from payment_calendar import business_days
from score_backtest import choose, load_errors, simulate


def test_growth_is_held_between_minus_15_and_plus_15_percent():
    days = business_days("2024-01-01", "2026-06-30")
    flat = pd.Series(100.0, index=days)
    assert abs(recent_growth(flat) - 1) < 0.02
    jump = flat.copy()
    jump.iloc[-130:] = 300.0
    assert recent_growth(jump) == 1.15
    drop = flat.copy()
    drop.iloc[-130:] = 10.0
    assert recent_growth(drop) == 0.85


def test_baseline_matches_each_payment_to_the_same_payment_last_year():
    medicare = load_daily()["Medicare"]
    known = medicare[medicare.index <= "2025-12-31"]
    target = business_days("2026-01-02", "2026-02-27")
    forecast = baseline(known, target, "Medicare")
    # The plan payment due February 1, 2026 was paid on Friday, January 30.
    assert forecast["2026-01-30"] > 10 * forecast["2026-01-29"]


def test_week_starts_on_monday():
    assert (week_of(business_days("2027-01-04", "2027-01-08")) == pd.Timestamp("2027-01-04")).all()


def test_each_line_uses_its_lowest_error_method():
    errors = load_errors()
    score, methods = choose(errors)
    assert len(methods) == 16
    assert "Hold Last Year" not in score.columns
    for line, method in methods.items():
        if line != "Customs Refunds":       # set by rule, not by score
            assert score.loc[line, method] == score.loc[line].min()


def test_past_tests_start_on_mondays_four_weeks_apart():
    starts = pd.DatetimeIndex(sorted(load_errors()["forecast_date"].unique()))
    assert (starts.day_of_week == 0).all()
    assert (np.diff(starts) == np.timedelta64(28, "D")).all()


def test_range_is_wider_with_larger_errors():
    rng = np.random.default_rng(1)
    errors = rng.normal(size=(30, 13))
    small = simulate(errors, np.random.default_rng(2))
    large = simulate(errors * 3, np.random.default_rng(2))
    assert np.allclose(large, small * 3)
