"""The calendar rules, checked against dates that are known."""
import pandas as pd
import pytest

from payment_calendar import build_events, build_features, business_days, is_business_day, on_or_after, on_or_before

DAY = pd.Timestamp


def paid_on(event, month_due):
    events = build_events(2026, 2027)
    match = events[(events["event"] == event) & (events["month_due"] == month_due)]
    assert len(match) == 1
    return match["date"].iloc[0]


def test_weekends_and_holidays_are_not_business_days():
    assert not is_business_day(DAY("2027-01-01"))      # New Year's Day
    assert not is_business_day(DAY("2027-01-18"))      # Martin Luther King Jr. Day
    assert not is_business_day(DAY("2027-02-15"))      # Presidents' Day
    assert not is_business_day(DAY("2027-01-03"))      # Sunday
    assert is_business_day(DAY("2027-01-04"))


def test_the_friday_before_a_saturday_holiday_stays_open():
    assert is_business_day(DAY("2026-07-03"))          # July 4, 2026 is a Saturday


def test_dates_move_to_the_nearest_business_day():
    assert on_or_before(DAY("2027-01-03")) == DAY("2026-12-31")
    assert on_or_after(DAY("2027-01-01")) == DAY("2027-01-04")


@pytest.mark.parametrize("event, month_due, date", [
    ("Social Security Due on the 3rd", "2027-01", "2026-12-31"),
    ("Social Security Due on the 3rd", "2027-04", "2027-04-02"),
    ("Medicare Plan Payments", "2027-01", "2027-01-04"),     # January is paid on the first business day
    ("Medicare Plan Payments", "2026-11", "2026-10-30"),     # other months move earlier
    ("Interest Due on the 15th", "2027-02", "2027-02-16"),   # interest moves later
    ("Corporate Tax Due", "2027-03", "2027-03-15"),
])
def test_known_payment_dates(event, month_due, date):
    assert paid_on(event, month_due) == DAY(date)


def test_the_forecast_period_has_13_weeks():
    days = business_days("2027-01-04", "2027-04-02")
    assert (days - pd.to_timedelta(days.day_of_week, unit="D")).nunique() == 13
    assert len(build_features(days)) == len(days)
