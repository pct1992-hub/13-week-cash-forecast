"""The app: its base case is the saved forecast, every input does what it says, and the download adds up."""
import io
import sys

import numpy as np
import pandas as pd
import pytest
from openpyxl import load_workbook
from streamlit.testing.v1 import AppTest

from conftest import ROOT

sys.path.insert(0, str(ROOT / "app"))
from excel_export import workbook                                                                    # noqa: E402
from planner import LINES, RECEIPTS, SIGN, TREASURY_PLAN, WEEKS, Assumptions, bridge, load_forecast, money, move, solve  # noqa: E402

ROUNDING = 16 * 13 * 0.5      # each line is rounded to the nearest million
FORECAST = load_forecast()
BASE = solve(FORECAST, Assumptions())
MIXED = Assumptions(percent={"Tax Refunds": 20, "Other Receipts": -10}, moves={"Tax Refunds": (-2, 50), "Medicare": (3, 100)},
                    items=[(25_000, 4), (-40_000, 8)], borrowing=np.full(WEEKS, 10_000.0), borrowing_name="Custom by Week", minimum=700_000, confidence=80)


def test_base_case_is_the_saved_forecast():
    saved = pd.read_csv(ROOT / "forecasts" / FORECAST.label / "weekly_summary.csv")
    for mine, column in ((BASE.closing, "cash_without_new_borrowing"), (BASE.low, "lower_80"), (BASE.high, "upper_80"), (BASE.needed, "borrowing_needed_to_date")):
        assert np.abs(mine - saved[column]).max() < ROUNDING, column
    assert BASE.chance_floor == pytest.approx(FORECAST.facts["chance_ever_below_floor"], abs=0.001)


def test_percent_change_moves_cash_by_that_share_of_the_line():
    result = solve(FORECAST, Assumptions(percent={"Interest on Treasury Securities": 10}))
    interest = BASE.lines[LINES.index("Interest on Treasury Securities")].sum()
    assert BASE.closing[-1] - result.closing[-1] == pytest.approx(0.1 * interest)


def test_moving_later_keeps_the_total_apart_from_cash_that_leaves_the_table():
    amounts = np.arange(1.0, 18.0)
    later = move(amounts, 2, 50)
    assert later[0] == 0.5 and later[2] == 1.5 + 0.5
    assert later.sum() == pytest.approx(amounts[:13].sum() - 0.5 * amounts[11:13].sum())


def test_moving_earlier_stops_at_the_first_week_and_brings_in_later_weeks():
    amounts = np.arange(1.0, 18.0)
    earlier = move(amounts, -2, 100)
    assert earlier[0] == 1 + 2 + 3 and earlier[12] == 15
    assert earlier.sum() == pytest.approx(amounts[:15].sum())


def test_no_move_changes_nothing():
    amounts = np.arange(1.0, 18.0)
    assert (move(amounts, 0, 0) == amounts[:13]).all() and (move(amounts, 3, 0) == amounts[:13]).all()


def test_borrowing_the_amount_needed_leaves_nothing_more_to_borrow():
    result = solve(FORECAST, Assumptions(borrowing=np.diff(BASE.needed, prepend=0)))
    assert result.needed.max() < 1


def test_higher_confidence_needs_more_borrowing():
    needed = [solve(FORECAST, Assumptions(confidence=c)).needed[-1] for c in (50, 80, 90, 99)]
    assert needed == sorted(needed) and needed[0] < needed[-1]


@pytest.mark.parametrize("week", [0, 5, 12])
def test_bridge_adds_up_to_the_change_in_closing_cash(week):
    result = solve(FORECAST, MIXED)
    assert sum(amount for _, amount in bridge(BASE, result, week)) == pytest.approx(result.closing[week] - BASE.closing[week])


@pytest.mark.parametrize("assumptions", [Assumptions(), MIXED], ids=["base", "mixed"])
def test_workbook_has_working_formulas_and_matches_the_app(assumptions):
    result = solve(FORECAST, assumptions)
    content = io.BytesIO(workbook(FORECAST, assumptions, result))
    values, formulas = load_workbook(content, data_only=True), load_workbook(content)
    table = values["13-Week Table"]
    rows = {table.cell(r, 1).value.strip(): r for r in range(7, table.max_row + 1) if table.cell(r, 1).value}
    for w in range(WEEKS):
        assert abs(table.cell(rows["Closing Cash"], w + 2).value - result.closing[w]) < ROUNDING
        assert abs(values["Range and Borrowing"].cell(6 + w, 6).value - result.needed[w]) < ROUNDING
        for name in ("Total Receipts", "Total Payments", "Net Operating Cash Flow", "Opening Cash", "Closing Cash"):
            assert str(formulas["13-Week Table"].cell(rows[name], w + 2).value).startswith("=")
    assert values.properties.creator == "Peter Thompson"


def test_money_is_written_plainly():
    assert [money(x) for x in (850_000, 183_308, -45_102, 1_250_000, 6_021, 0)] == ["$850 billion", "$183 billion", "-$45 billion", "$1.25 trillion", "$6 billion", "$0 billion"]


@pytest.fixture
def app():
    page = AppTest.from_file(str(ROOT / "app/streamlit_app.py"), default_timeout=60).run()
    assert not page.exception
    return page


def numbers(page):
    """The three headline numbers, which come after the page title."""
    return [h.value.replace("\\", "") for h in page.main.header[1:4]]


def test_page_opens_on_the_saved_forecast(app):
    assert numbers(app)[0] == money(BASE.closing.min()) and numbers(app)[2] == money(BASE.needed[-1])
    assert "Base case" in app.success[0].value


def test_every_ready_made_case_runs_and_reset_restores_the_base_case(app):
    start = numbers(app)
    for name in app.selectbox(key="scenario").options[1:]:
        app.selectbox(key="scenario").select(name).run()
        assert not app.exception, name
        assert numbers(app) != start, name
        assert "your assumptions, not the saved forecast" in app.info[0].value
    app.number_input(key="minimum").set_value(500).run()
    next(b for b in app.button if b.label == "Reset").click().run()
    assert numbers(app) == start and not app.info
    assert app.number_input(key="minimum").value == 850


def test_every_input_changes_the_result(app):
    start = numbers(app)
    app.slider(key="percent_Withheld Income and Payroll Taxes").set_value(5).run()
    after = [numbers(app)]
    app.multiselect(key="moved_lines").set_value(["Tax Refunds"]).run()
    app.select_slider(key="weeks_Tax Refunds").set_value(-3).run()
    after.append(numbers(app))
    app.slider(key="share_Tax Refunds").set_value(40).run()
    after.append(numbers(app))
    app.number_input(key="items").set_value(1).run()
    app.number_input(key="item_amount_0").set_value(75).run()
    after.append(numbers(app))
    app.radio(key="item_way_0").set_value("Cash In").run()
    after.append(numbers(app))
    app.radio(key="borrowing").set_value("Custom by Week").run()
    app.number_input(key="borrow_3").set_value(120).run()
    after.append(numbers(app))
    app.slider(key="confidence").set_value(75).run()
    after.append(numbers(app))
    app.number_input(key="minimum").set_value(600).run()
    after.append(numbers(app))
    assert not app.exception
    steps = [start] + after
    assert all(a != b for a, b in zip(steps, steps[1:]))
    assert len(app.info[0].value.split("\n- ")) - 1 == 6      # one line for each change
