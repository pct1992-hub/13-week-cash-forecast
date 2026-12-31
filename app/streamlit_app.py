"""13-Week Cash Planner. Run it with: streamlit run app/streamlit_app.py"""
import json

import numpy as np
import pandas as pd
import streamlit as st

from charts import SETTINGS, bridge_chart, cash_chart
from excel_export import workbook
from planner import (CONFIDENCE, FLOOR, LINES, MINIMUM, PAYMENTS, RECEIPTS, ROOT, TREASURY_PLAN, WEEKS, Assumptions, bridge, chance, day,
                     describe, load_forecast, money, solve)

REPOSITORY = "https://github.com/pct1992-hub/13-week-cash-forecast"
NO_BORROWING, PLAN, CUSTOM = "None", "Treasury's Plan", "Custom by Week"
MOST_ITEMS = 5
# Each ready-made case fills in the same inputs a person can change by hand.
SCENARIOS = {
    "Base Case": {},
    "Tax Refunds Paid Two Weeks Early": {"moved_lines": ["Tax Refunds"], "weeks_Tax Refunds": -2, "share_Tax Refunds": 100},
    "Tax Refunds Up 20%": {"percent_Tax Refunds": 20},
    "Customs and Excise Taxes Down 25%": {"percent_Customs and Excise Taxes": -25},
    "Withheld Taxes Down 5%": {"percent_Withheld Income and Payroll Taxes": -5},
    "Interest Up 10%": {"percent_Interest on Treasury Securities": 10},
    "Treasury Borrows as Planned": {"borrowing": PLAN},
}

st.set_page_config(page_title="13-Week Cash Planner", page_icon="💵", layout="wide",
                   menu_items={"About": "13-Week Cash Planner by Peter Thompson. An independent project, not connected to the US Treasury."})


@st.cache_resource
def get_forecast():
    return load_forecast()


@st.cache_data
def get_tests():
    return json.loads((ROOT / "data/processed/test_results.json").read_text())


def plain(text):
    """Dollar signs would otherwise be read as math."""
    return text.replace("$", "\\$")


def defaults():
    start = {f"percent_{name}": 0 for name in LINES}
    start |= {f"weeks_{name}": 1 for name in LINES} | {f"share_{name}": 100 for name in LINES} | {"moved_lines": []}
    start |= {"items": 0} | {f"item_amount_{i}": 0 for i in range(MOST_ITEMS)}
    start |= {f"item_way_{i}": "Cash Out" for i in range(MOST_ITEMS)} | {f"item_week_{i}": 0 for i in range(MOST_ITEMS)}
    start |= {"borrowing": NO_BORROWING} | {f"borrow_{w}": 0 for w in range(WEEKS)}
    return start | {"minimum": MINIMUM // 1000, "confidence": CONFIDENCE}


def reset():
    st.session_state.update(defaults() | {"scenario": "Base Case"})


def use_scenario():
    """Fill in the inputs. The minimum and the confidence stay as they are, because they are policy choices."""
    keep = {k: v for k, v in defaults().items() if k not in ("minimum", "confidence")}
    st.session_state.update(keep | SCENARIOS[st.session_state["scenario"]])


def on_screen(key):
    """Some inputs only show when they are needed, such as the weeks for a line that moves."""
    kind, _, name = key.rpartition("_")
    if kind in ("weeks", "share"):
        return name in st.session_state["moved_lines"]
    if key.startswith("item_"):
        return int(name) < st.session_state["items"]
    return kind != "borrow" or st.session_state["borrowing"] == CUSTOM


for key, value in (defaults() | {"scenario": "Base Case"}).items():
    st.session_state.setdefault(key, value)
for key in defaults():
    if not on_screen(key):      # Streamlit forgets an input that is hidden, unless its value is set again
        st.session_state[key] = st.session_state[key]

forecast = get_forecast()
weeks = forecast.weeks
week_name = lambda w: f"Week of {day(weeks[w])}"

with st.sidebar:
    st.header("Change the Assumptions")
    st.caption("Amounts are in billions of dollars. Results update right away.")

    with st.expander("Cash Policy", expanded=True):
        st.number_input("Minimum Cash Balance", 0, 2000, step=25, key="minimum")
        st.caption("The least cash to hold at the end of any week.")
        st.slider("Chance of Staying Above the Minimum", 50, 99, format="%d%%", key="confidence")
        st.caption("How sure to be, each week, that cash stays above the minimum. A higher chance needs more borrowing.")

    for title, names, text in (("Receipts", RECEIPTS, "Raise or lower cash coming in from one line, in every week."),
                               ("Payments", PAYMENTS, "Raise or lower cash going out for one line, in every week.")):
        with st.expander(title):
            st.caption(text)
            for name in names:
                st.slider(name, -50, 50, format="%d%%", key=f"percent_{name}")

    with st.expander("Timing"):
        st.multiselect("Lines to Move", LINES, key="moved_lines", placeholder="Choose lines")
        st.caption("Pay or receive a line one to four weeks earlier or later than forecast.")
        for name in st.session_state["moved_lines"]:
            st.markdown(f"**{name}**")
            st.select_slider("Weeks Moved", [-4, -3, -2, -1, 1, 2, 3, 4], key=f"weeks_{name}",
                             format_func=lambda n: f"{abs(n)} {'Later' if n > 0 else 'Earlier'}")
            st.slider("Share That Moves", 0, 100, step=5, format="%d%%", key=f"share_{name}")
        if st.session_state["moved_lines"]:
            st.caption("Earlier: nothing moves before the first week, and cash due after April 2 moves in, using the same methods run "
                       "four weeks further. Later: cash moved past April 2 leaves the table, and cash due before January 4 stays put.")

    with st.expander("One-Time Items"):
        st.number_input("Number of Items", 0, MOST_ITEMS, key="items")
        st.caption("Add a single payment or receipt that is not in the forecast.")
        for i in range(st.session_state["items"]):
            with st.container(border=True):
                st.number_input(f"Item {i + 1} Amount", 0, 2000, step=5, key=f"item_amount_{i}")
                st.radio(f"Item {i + 1} Direction", ["Cash In", "Cash Out"], horizontal=True, key=f"item_way_{i}")
                st.selectbox(f"Item {i + 1} Week", range(WEEKS), format_func=week_name, key=f"item_week_{i}")

    with st.expander("Borrowing"):
        st.radio("New Borrowing", [NO_BORROWING, PLAN, CUSTOM], key="borrowing")
        st.caption("Borrowing on top of replacing debt that comes due.")
        if st.session_state["borrowing"] == PLAN:
            st.caption(plain(f"On November 2, 2026, the Treasury said it expected to borrow {money(TREASURY_PLAN)} from January to March 2027. "
                             "Here it is spread evenly over the 13 weeks. The Treasury's measure is not the same as net borrowing in the daily data."))
        elif st.session_state["borrowing"] == CUSTOM:
            st.caption("Use a minus sign to pay debt down.")
            for w in range(WEEKS):
                st.number_input(week_name(w), -1000, 1000, step=5, key=f"borrow_{w}")

s = st.session_state
borrowing = {NO_BORROWING: np.zeros(WEEKS), PLAN: np.full(WEEKS, TREASURY_PLAN / WEEKS),
             CUSTOM: np.array([s[f"borrow_{w}"] * 1000.0 for w in range(WEEKS)])}[s["borrowing"]]
assumptions = Assumptions(
    percent={name: s[f"percent_{name}"] for name in LINES if s[f"percent_{name}"]},
    moves={name: (s[f"weeks_{name}"], s[f"share_{name}"]) for name in s["moved_lines"]},
    items=[(s[f"item_amount_{i}"] * (1000 if s[f"item_way_{i}"] == "Cash In" else -1000), s[f"item_week_{i}"])
           for i in range(s["items"]) if s[f"item_amount_{i}"]],
    borrowing=borrowing, borrowing_name=s["borrowing"], minimum=s["minimum"] * 1000, confidence=s["confidence"])
base = solve(forecast, Assumptions())
result = solve(forecast, assumptions)
changes = describe(assumptions, weeks)
cash_changed = not np.allclose(base.closing, result.closing, atol=0.5)
mode = "dark" if st.context.theme.type == "dark" else "light"

st.header("13-Week Cash Planner")
st.markdown("How much cash will the US Treasury have each week, and how much borrowing keeps it above a minimum? Change the assumptions and see the new result. "
            f"By Peter Thompson. [See the code and method]({REPOSITORY}).")
opening = money(forecast.facts["opening_cash"])
about_forecast = (f"**{forecast.status} forecast, {day(weeks[0])} to April 2, 2027.** Made {day(forecast.made_on, True)}, "
                  f"with data through {day(forecast.data_through, True)}.")
if forecast.status == "Final":
    st.markdown(about_forecast + " It has not been changed since.")
else:
    source = "a placeholder" if forecast.status == "Draft" else "partly an estimate"
    st.warning(plain(f"{about_forecast} The opening balance of {opening} is {source}. The final forecast comes on January 4, 2027, "
                     "with the Treasury's December 31 cash statement."), icon=":material/pending:")

left, right = st.columns([3, 1], vertical_alignment="bottom")
left.selectbox("Start From a Ready-Made Case", list(SCENARIOS), key="scenario", on_change=use_scenario)
right.button("Reset", on_click=reset, width="stretch", icon=":material/restart_alt:")
st.caption("To set your own assumptions, use the panel on the left. On a phone, tap the arrows at the top left to open it.")

if changes:
    st.info(plain("**These results use your assumptions, not the saved forecast.**\n" + "\n".join(f"- {text}" for text in changes)), icon=":material/edit:")
else:
    st.success("**Base case.** These results are the saved forecast, with no changes.", icon=":material/check_circle:")


def headline(column, label, value, note):
    """One headline number. Text wraps in a narrow window, where st.metric would cut it off."""
    with column.container(border=True, height="stretch"):
        st.markdown(label)
        st.header(plain(value), anchor=False)
        st.caption(plain(note))


first, second, third = st.columns(3)
low = result.lowest
headline(first, "Lowest Balance", money(result.closing[low]),
         f"At the end of the week of {day(weeks[low])}." + (f" Base case: {money(base.closing.min())}." if cash_changed else ""))
headline(second, "Chance of Falling Below the Minimum", chance(result.chance_minimum),
         f"In at least one of the 13 weeks, with a minimum of {money(assumptions.minimum)}. Below {money(FLOOR)}: {chance(result.chance_floor).lower()}.")
headline(third, "More Borrowing Needed" if result.borrowing.any() else "Borrowing Needed", money(result.needed[-1]),
         f"By April 2, under these assumptions, to stay above {money(assumptions.minimum)} with {assumptions.confidence}% confidence each week."
         + (f" This is on top of the {money(result.borrowing.sum())} entered." if result.borrowing.any() else ""))

chart_tab, table_tab, bridge_tab, about_tab = st.tabs(["Cash Chart", "13-Week Table", "What Changed", "About"])

with chart_tab:
    st.plotly_chart(cash_chart(weeks, base, result, assumptions.minimum, cash_changed, mode), theme=None, config=SETTINGS, key="cash_chart")
    st.caption(plain(f"The shaded range should hold the result about 80% of the time, judging by past tests. It is not a guarantee, and it keeps the same width "
                     f"whatever you change. The {money(FLOOR)} marker is the rough minimum in the Treasury's 2015 cash policy. "
                     "Balances are at the end of each week and can be lower within the week."))

with table_tab:
    rows, kinds = [], []

    def add(name, amounts=None, kind="", total=True):
        """One table row. A row with no amounts is a section heading."""
        cells = [""] * (WEEKS + 1) if amounts is None else [f"{x / 1000:,.1f}" for x in amounts] + [f"{sum(amounts) / 1000:,.1f}" if total else ""]
        rows.append([name] + [cell.replace("-0.0", "0.0") if cell == "-0.0" else cell for cell in cells])
        kinds.append(kind)

    add("Opening Cash", result.opening, "bold", False)
    add("Receipts", kind="heading")
    for name in RECEIPTS:
        add(name, result.lines[LINES.index(name)])
    if result.items_in.any():
        add("One-Time Cash In", result.items_in)
    add("Total Receipts", result.lines[:len(RECEIPTS)].sum(axis=0) + result.items_in, "bold")
    add("Payments", kind="heading")
    for name in PAYMENTS:
        add(name, result.lines[LINES.index(name)])
    if result.items_out.any():
        add("One-Time Cash Out", result.items_out)
    add("Total Payments", result.lines[len(RECEIPTS):].sum(axis=0) + result.items_out, "bold")
    add("Net Operating Cash Flow", result.net, "bold")
    add("New Borrowing", result.borrowing)
    add("Closing Cash", result.closing, "bold", False)
    add("Range and Borrowing Needed", kind="heading")
    add("Lower End of 80% Range", result.low, total=False)
    add("Upper End of 80% Range", result.high, total=False)
    add("Borrowing Needed to Date", result.needed, total=False)
    table = pd.DataFrame(rows, columns=["Line"] + [f"{w:%b} {w.day}" for w in weeks] + ["Total"])
    look = {"bold": "font-weight: bold; background-color: rgba(128,128,128,0.12)", "heading": "font-weight: bold", "": ""}
    styled = table.style.apply(lambda row: [look[kinds[row.name]]] * len(row), axis=1)
    st.subheader("13-Week Cash Table")
    st.caption("Billions of dollars. Each column is the week starting on that Monday.")
    st.dataframe(styled, height=35 * (len(table) + 1) + 3, row_height=35, hide_index=True,
                 column_config={"Line": st.column_config.TextColumn(width=235, pinned=True)}
                 | {k: st.column_config.TextColumn(width=66, alignment="right") for k in table.columns[1:]})
    st.download_button("Download the Excel Workbook", workbook(forecast, assumptions, result),
                       file_name=f"13_week_cash_plan_{'my_assumptions' if changes else 'base_case'}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", icon=":material/download:", on_click="ignore")
    st.caption("The workbook is in millions of dollars, and its totals are working formulas.")

with bridge_tab:
    if cash_changed:
        week = st.selectbox("Compare Closing Cash at the End Of", range(WEEKS), index=WEEKS - 1, format_func=week_name, key="bridge_week")
        parts = bridge(base, result, week)
        if parts:
            st.plotly_chart(bridge_chart(base.closing[week], result.closing[week], parts, mode), theme=None, config=SETTINGS, key="bridge_chart")
            st.caption("Blue adds to cash and red takes away from it. The bars add up to the change in closing cash.")
        else:
            st.markdown("Your changes do not affect closing cash by the end of this week. Try a later week.")
    elif changes:
        st.markdown("Your changes do not move cash. A new minimum or confidence level changes only the borrowing needed.")
    else:
        st.markdown("Nothing has changed yet. Pick a ready-made case or change an assumption, and this page will show what moved cash, line by line.")

with about_tab:
    tests = get_tests()
    st.subheader("What This Shows")
    st.markdown("A company's finance team uses a 13-week cash forecast to see when money comes in, when it goes out, and how much it may need to borrow. "
                "This one treats the US Treasury as the company, because it publishes its deposits and withdrawals by category every business day. "
                "The method carries over to a company. The numbers do not: the Treasury can borrow in ways no business can, and its cash balance is partly a policy choice.")
    st.table(pd.DataFrame([("Withheld taxes, individual and corporate taxes, customs", "Customer collections"),
                           ("Federal salaries and military pay", "Payroll"), ("Medicare, Medicaid, and defense payments", "Vendor payments"),
                           ("Social Security and veterans benefits", "Fixed, scheduled obligations"), ("Tax refunds", "Customer refunds and rebates"),
                           ("Interest on Treasury securities", "Interest on debt"), ("Debt issued and repaid", "Drawing on and repaying a credit line"),
                           ("Treasury General Account balance", "Operating bank account")], columns=["US Treasury", "A Company"]).set_index("US Treasury"))
    st.subheader("How Accurate the Method Was in Past Tests")
    st.markdown(f"The method was tested from {tests['starts']} past start dates. Many of the tests share weeks, so they are not fully separate.")
    st.table(pd.DataFrame([(f"Week {w}", plain(money(tests["chosen"][w])), plain(money(tests["baseline"][w]))) for w in ("4", "8", "13")],
                          columns=["Average Error in Ending Cash", "This Method", "Same Period Last Year, Adjusted for Growth"]).set_index("Average Error in Ending Cash"))
    st.markdown(f"The 80% range held the result {tests['held']:.0%} of the time without customs refunds, and {tests['held_all']:.0%} of the time with them.")
    st.subheader("What the Base Case Assumes")
    refunds = "Tax refunds repeat the same weeks of 2026, with no added growth." if forecast.facts["refunds"] == "hold" else "Tax refunds come from the best-scoring model."
    st.markdown(plain(f"- Opening cash is {opening}.\n- Maturing debt is replaced. Borrowing needed is on top of that.\n- {refunds}\n"
                      "- Customs refunds, which have been mostly tariff refunds since May 2026, continue at the average of the last eight weeks."))
    st.subheader("Limitations")
    st.markdown("- New laws, government shutdowns, and debt limit rules can change cash quickly. The forecast cannot predict them.\n"
                "- Categories were regrouped to compare across years, so some older lines are approximate.\n"
                "- The forecast covers 13 weeks. It says nothing about long-term finances.\n"
                "- The range leaves out past surprises in customs refunds, so it is somewhat too narrow if they happen again.\n"
                "- Extra borrowing does not add interest here, because most of it would fall after the 13 weeks.\n"
                "- A real company would also use its own invoices, orders, and payment terms. This data has no equivalent.")
    st.subheader("Source")
    st.markdown("US Treasury Fiscal Data, [Daily Treasury Statement](https://fiscaldata.treasury.gov/datasets/daily-treasury-statement/). "
                "This is an independent project by Peter Thompson. It is not connected to the US Treasury.")
