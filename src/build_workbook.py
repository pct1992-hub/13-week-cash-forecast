"""Build the Excel workbook of the 13-week forecast, with working formulas for every total.

Usage: python src/build_workbook.py draft-2026-12-29
"""
import json
import sys
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as col
from openpyxl.worksheet.properties import PageSetupProperties

ROOT = Path(__file__).resolve().parents[1]
MONEY = "#,##0;(#,##0);-"
BLUE, GREEN, BOLD = Font(name="Arial", size=10, color="0000FF"), Font(name="Arial", size=10, color="008000"), Font(name="Arial", size=10, bold=True)
PLAIN, TITLE, NOTE = Font(name="Arial", size=10), Font(name="Arial", size=14, bold=True), Font(name="Arial", size=9, italic=True, color="595959")
HEAD, HEAD_FILL = Font(name="Arial", size=10, bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F3864")
INPUT_FILL, TOP = PatternFill("solid", fgColor="FFFF99"), Border(top=Side(style="thin"))
RECEIPTS = ["Withheld Income and Payroll Taxes", "Individual Taxes Not Withheld", "Corporate Income Taxes",
            "Customs and Excise Taxes", "Other Receipts"]
PAYMENTS = ["Social Security and SSI", "Medicare", "Medicaid and Other HHS Programs", "Interest on Treasury Securities",
            "Payroll and Employee Benefits", "Defense Vendor Payments", "Veterans Programs", "Tax Refunds",
            "Customs Refunds", "Unclassified Payments", "Other Payments"]


def put(ws, cell, value, font=PLAIN, fmt=None, fill=None):
    ws[cell] = value
    ws[cell].font = font
    if fmt:
        ws[cell].number_format = fmt
    if fill:
        ws[cell].fill = fill


def header(ws, row, labels, first_width=38, width=13):
    for i, label in enumerate(labels, start=1):
        put(ws, f"{col(i)}{row}", label, HEAD, fill=HEAD_FILL)
        ws[f"{col(i)}{row}"].alignment = Alignment(horizontal="left" if i == 1 else "center", vertical="center", wrap_text=True)
        ws.column_dimensions[col(i)].width = first_width if i == 1 else width


def main():
    folder = ROOT / "forecasts" / sys.argv[1]
    facts = json.loads((folder / "facts.json").read_text())
    data = pd.read_csv(folder / "forecast.csv").pivot(index="line", columns="week", values="amount")
    summary = pd.read_csv(folder / "weekly_summary.csv")
    weeks = list(data.columns)
    draft = "draft" in sys.argv[1]
    book = Workbook()

    ws = book.active
    ws.title = "13-Week Forecast"
    put(ws, "A1", "13-Week Cash Forecast, January 4 to April 2, 2027" + (" (Draft)" if draft else ""), TITLE)
    put(ws, "A2", f"US Treasury, in millions of dollars. Data through {pd.Timestamp(facts['data_through']):%B %-d, %Y}. Prepared by Peter Thompson.", NOTE)
    put(ws, "A4", "Opening Cash, January 4, 2027", BOLD)
    put(ws, "B4", facts["opening_cash"], BLUE, MONEY, INPUT_FILL)
    if draft:
        put(ws, "C4", "Placeholder: Treasury's own estimate for the end of December (November 2, 2026). To be replaced on January 3.", NOTE)
    put(ws, "A5", "Minimum Cash Balance", BOLD)
    put(ws, "B5", facts["minimum"], BLUE, MONEY, INPUT_FILL)
    put(ws, "C5", "Chosen by Peter Thompson. Change the yellow cells to update the tables.", NOTE)
    header(ws, 7, ["Line"] + [pd.Timestamp(w).strftime("Week of\n%b %-d") for w in weeks] + ["13-Week Total"])
    ws.row_dimensions[7].height = 30
    last, total = col(len(weeks) + 1), col(len(weeks) + 2)
    row = 8
    put(ws, f"A{row}", "Opening Cash", BOLD)
    opening_row = row
    row += 1
    put(ws, f"A{row}", "Receipts", BOLD)

    def block(names, row):
        first = row + 1
        for name in names:
            row += 1
            put(ws, f"A{row}", "  " + name)
            for i, week in enumerate(weeks):
                put(ws, f"{col(i + 2)}{row}", int(data.loc[name, week]), BLUE, MONEY)
            put(ws, f"{total}{row}", f"=SUM(B{row}:{last}{row})", PLAIN, MONEY)
        return first, row

    r1, r2 = block(RECEIPTS, row)
    receipts_row = r2 + 1
    put(ws, f"A{receipts_row + 1}", "Payments", BOLD)
    p1, p2 = block(PAYMENTS, receipts_row + 1)
    payments_row = p2 + 1
    net_row, closing_row = payments_row + 1, payments_row + 2
    for label, r in (("Total Receipts", receipts_row), ("Total Payments", payments_row), ("Net Operating Cash Flow", net_row),
                     ("Closing Cash Before New Borrowing", closing_row)):
        put(ws, f"A{r}", label, BOLD)
    for i in range(len(weeks) + 1):
        c = col(i + 2)
        put(ws, f"{c}{receipts_row}", f"=SUM({c}{r1}:{c}{r2})", BOLD, MONEY)
        put(ws, f"{c}{payments_row}", f"=SUM({c}{p1}:{c}{p2})", BOLD, MONEY)
        put(ws, f"{c}{net_row}", f"={c}{receipts_row}-{c}{payments_row}", BOLD, MONEY)
        if i < len(weeks):
            put(ws, f"{c}{opening_row}", "=$B$4" if i == 0 else f"={col(i + 1)}{closing_row}", BOLD, MONEY)
            put(ws, f"{c}{closing_row}", f"={c}{opening_row}+{c}{net_row}", BOLD, MONEY)
    for r in (receipts_row, payments_row, net_row, closing_row):
        for i in range(1, len(weeks) + 3):
            ws[f"{col(i)}{r}"].border = TOP
    put(ws, f"A{closing_row + 2}", "Maturing debt is assumed to be replaced. New borrowing is on the next tab.", NOTE)
    ws.freeze_panes = "B8"

    rs = book.create_sheet("Range and Borrowing")
    put(rs, "A1", "Range and Borrowing Needed" + (" (Draft)" if draft else ""), TITLE)
    put(rs, "A2", "In millions of dollars. Borrowing needed under these assumptions, to stay above the minimum with 90% confidence in each week.", NOTE)
    header(rs, 4, ["Week Starting", "Closing Cash Before New Borrowing", "Lower End of 80% Range", "Upper End of 80% Range", "Minimum Cash Balance",
                   "Borrowing Needed to Date", "New Borrowing This Week", "Chance Below $150 Billion"], 16, 17)
    rs.row_dimensions[4].height = 45
    for i, s in summary.iterrows():
        r = i + 5
        put(rs, f"A{r}", pd.Timestamp(s["week"]).strftime("%b %-d, %Y"))
        put(rs, f"B{r}", f"='13-Week Forecast'!{col(i + 2)}{closing_row}", GREEN, MONEY)
        put(rs, f"C{r}", f"=B{r}-{int(s['cash_without_new_borrowing'] - s['lower_80'])}", PLAIN, MONEY)
        put(rs, f"D{r}", f"=B{r}+{int(s['upper_80'] - s['cash_without_new_borrowing'])}", PLAIN, MONEY)
        put(rs, f"E{r}", "='13-Week Forecast'!$B$5", GREEN, MONEY)
        put(rs, f"F{r}", f"=MAX({'0' if i == 0 else f'F{r - 1}'},E{r}-C{r})", BOLD, MONEY)
        put(rs, f"G{r}", f"=F{r}" if i == 0 else f"=F{r}-F{r - 1}", PLAIN, MONEY)
        put(rs, f"H{r}", float(s["chance_below_floor"]), BLUE, "0%")
    end = 4 + len(summary)
    put(rs, f"A{end + 2}", "The distance from the forecast to each end of the range comes from errors in past tests. The range is not a guarantee.", NOTE)
    put(rs, f"A{end + 3}", "The chance below $150 billion is a saved result and does not change with the yellow cells.", NOTE)
    chart = LineChart()
    chart.title, chart.height, chart.width = "Cash Before New Borrowing", 10, 26
    chart.y_axis.title, chart.x_axis.title = "Millions of Dollars", "Week Starting"
    chart.add_data(Reference(rs, min_col=2, max_col=5, min_row=4, max_row=end), titles_from_data=True)
    chart.set_categories(Reference(rs, min_col=1, min_row=5, max_row=end))
    for series, color, dash in zip(chart.series, ("1F3864", "8FAADC", "8FAADC", "C55A11"), (None, "dash", "dash", None)):
        series.graphicalProperties.line.solidFill = color
        series.graphicalProperties.line.width = 28000 if dash is None else 15000
        series.graphicalProperties.line.dashStyle = dash
        series.smooth = False
    chart.y_axis.number_format = "#,##0"
    chart.legend.position = "b"
    chart.roundedCorners = False
    for part in (chart.legend, chart.title, chart.x_axis.title, chart.y_axis.title):
        part.overlay = False
    chart.x_axis.delete = chart.y_axis.delete = False
    rs.add_chart(chart, f"A{end + 5}")

    ts = book.create_sheet("Past Tests")
    tests = json.loads((ROOT / "data/processed/test_results.json").read_text())
    put(ts, "A1", "How the Method Did in Past Tests", TITLE)
    put(ts, "A2", f"{tests['starts']} start dates from {pd.Timestamp(tests['first']):%B %-d, %Y} to {pd.Timestamp(tests['last']):%B %-d, %Y}, four weeks apart. Many share weeks, so they are not fully separate tests.", NOTE)
    header(ts, 4, ["Average Error in Ending Cash ($ Millions)", "Chosen Methods", "Same Period Last Year", "Improvement"], 44, 18)
    for i, week in enumerate(("4", "8", "13")):
        r = 5 + i
        put(ts, f"A{r}", f"Week {week}")
        put(ts, f"B{r}", tests["chosen"][week], BLUE, MONEY)
        put(ts, f"C{r}", tests["baseline"][week], BLUE, MONEY)
        put(ts, f"D{r}", f"=1-B{r}/C{r}", PLAIN, "0%")
    for r, (label, value) in enumerate((("Lowest Week Called Exactly", tests["low_exact"]), ("Lowest Week Called Within One Week", tests["low_near"]),
                                        ("80% Range Held the Result, Excluding Tariff Refunds", tests["held"]),
                                        ("80% Range Held the Result, Including Tariff Refunds", tests["held_all"])), start=9):
        put(ts, f"A{r}", label)
        put(ts, f"B{r}", value, BLUE, "0%")
    header(ts, 14, ["Line", "Method Chosen"], 52, 24)
    for i, name in enumerate(RECEIPTS + PAYMENTS):
        put(ts, f"A{15 + i}", name)
        put(ts, f"B{15 + i}", facts["methods"][name])

    cs = book.create_sheet("Payment Calendar")
    put(cs, "A1", "Payment Calendar", TITLE)
    header(cs, 3, ["Date Paid or Due", "Event", "Main Line Affected"], 18, 36)
    for i, e in pd.read_csv(folder / "calendar.csv").iterrows():
        put(cs, f"A{4 + i}", pd.Timestamp(e["date"]).strftime("%a, %b %-d, %Y"))
        put(cs, f"B{4 + i}", e["event"])
        put(cs, f"C{4 + i}", e["line_affected"])

    ns = book.create_sheet("Notes")
    ns.column_dimensions["A"].width = 120
    put(ns, "A1", "Notes and Limitations", TITLE)
    notes = ["Source: US Treasury Fiscal Data, Daily Treasury Statement, downloaded December 29, 2026.",
             "Blue numbers are saved inputs or model results. Black numbers are formulas. Green numbers come from another tab.",
             "Balances are at the end of each week. The balance inside a week can be lower.",
             "Customs refunds are assumed to continue at the average of the last eight weeks. The range leaves out past tariff refund surprises.",
             "The IRS has not announced the start of the 2027 filing season. The last Monday of January is assumed.",
             "Tax refunds are assumed to repeat the same weeks of 2026, with no added growth." if facts["refunds"] == "hold" else
             "Tax refunds come from the best-scoring model, which adds growth to the 2026 level.",
             "New laws, shutdowns, and debt limit rules can change cash quickly. The model cannot predict them.",
             "Amounts are rounded to the nearest million dollars, so totals can differ slightly from the sum of the lines."]
    if facts["refunds"] == "hold":
        put(ts, f"A{15 + len(RECEIPTS + PAYMENTS) + 1}", "The results above were tested with the best-scoring model for Tax Refunds. Holding last year's refunds did about as well for that line.", NOTE)
    for i, text in enumerate(notes):
        put(ns, f"A{3 + i}", text)
        ns[f"A{3 + i}"].alignment = Alignment(wrap_text=True)
    for sheet in book:
        sheet.sheet_view.showGridLines = False
        sheet.page_setup.orientation = "landscape"
        sheet.page_setup.fitToWidth, sheet.page_setup.fitToHeight = 1, 0
        sheet.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    rs.page_setup.fitToHeight = 1
    book.properties.creator = book.properties.lastModifiedBy = "Peter Thompson"
    book.properties.title = "13-Week Cash Forecast"
    path = folder / "13_week_cash_forecast.xlsx"
    book.save(path)
    print(path)


if __name__ == "__main__":
    main()
