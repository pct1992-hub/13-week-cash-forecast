"""The Excel download. Totals are working formulas, saved with their results so previews show them too."""
import io
from datetime import datetime

import xlsxwriter
from xlsxwriter.utility import xl_col_to_name as col

from planner import LINES, PAYMENTS, RECEIPTS, WEEKS, day, describe

MONEY = "#,##0;(#,##0);-"


def workbook(forecast, a, r):
    changes = describe(a, forecast.weeks)
    buffer = io.BytesIO()
    book = xlsxwriter.Workbook(buffer, {"in_memory": True})
    book.set_properties({"title": "13-Week Cash Plan", "author": "Peter Thompson", "created": datetime.now()})
    base = {"font_name": "Arial", "font_size": 10}
    f = lambda **k: book.add_format(base | k)
    plain, bold, note = f(), f(bold=True), f(font_size=9, italic=True, font_color="#595959")
    title = f(bold=True, font_size=14)
    head = f(bold=True, font_color="#FFFFFF", bg_color="#1F3864", align="center", valign="vcenter", text_wrap=True)
    head_left = f(bold=True, font_color="#FFFFFF", bg_color="#1F3864", valign="vcenter")
    given = f(font_color="#0000FF", num_format=MONEY)
    yellow = f(font_color="#0000FF", num_format=MONEY, bg_color="#FFFF99")
    number, total = f(num_format=MONEY), f(num_format=MONEY, bold=True, top=1)
    label_total, number_bold = f(bold=True, top=1), f(num_format=MONEY, bold=True)
    source = (f"{forecast.status} forecast made {day(forecast.made_on, True)}. Data through {day(forecast.data_through, True)}. "
              "In millions of dollars. Made with the 13-Week Cash Planner by Peter Thompson.")
    case = "Uses your assumptions, not the saved forecast. See the Assumptions tab." if changes else "Base case: the saved forecast, with no changes."

    ws = book.add_worksheet("13-Week Table")
    ws.write(0, 0, "13-Week Cash Plan", title)
    ws.write(1, 0, source, note)
    ws.write(2, 0, case, bold)
    ws.write(3, 0, f"Opening Cash, {day(forecast.weeks[0], True)}", bold)
    ws.write(3, 1, forecast.facts["opening_cash"], yellow)
    ws.write(3, 2, "Change this cell and the totals below update.", note)
    top = 5
    ws.write(top, 0, "Line", head_left)
    for w, week in enumerate(forecast.weeks):
        ws.write(top, w + 1, f"Week of\n{week:%b} {week.day}", head)
    ws.write(top, WEEKS + 1, "13-Week Total", head)
    ws.set_row(top, 30)
    ws.set_column(0, 0, 38, plain)
    ws.set_column(1, WEEKS + 1, 12, plain)
    last, sum_col = col(WEEKS), WEEKS + 1

    def values(row, name, amounts):
        ws.write(row, 0, "  " + name, plain)
        for w in range(WEEKS):
            ws.write_number(row, w + 1, round(amounts[w]), given)
        ws.write_formula(row, sum_col, f"=SUM(B{row + 1}:{last}{row + 1})", number, sum(round(x) for x in amounts))

    def totals(row, name, formula, results, whole=None):
        ws.write(row, 0, name, label_total)
        for w in range(WEEKS):
            ws.write_formula(row, w + 1, formula(col(w + 1)), total, results[w])
        if whole is None:
            ws.write_blank(row, sum_col, None, total)
        else:
            ws.write_formula(row, sum_col, formula(col(sum_col)), total, whole)

    whole = r.lines.round()
    receipts = [(n, whole[LINES.index(n)]) for n in RECEIPTS] + ([("One-Time Cash In", r.items_in)] if r.items_in.any() else [])
    payments = [(n, whole[LINES.index(n)]) for n in PAYMENTS] + ([("One-Time Cash Out", r.items_out)] if r.items_out.any() else [])
    sums = {k: [sum(round(x[w]) for _, x in rows) for w in range(WEEKS)] for k, rows in (("in", receipts), ("out", payments))}
    net = [i - o for i, o in zip(sums["in"], sums["out"])]
    borrowing = [round(x) for x in r.borrowing]
    closing, cash = [], forecast.facts["opening_cash"]
    for w in range(WEEKS):
        cash += net[w] + borrowing[w]
        closing.append(cash)

    opening_row = row = top + 1
    row += 1
    ws.write(row, 0, "Receipts", bold)
    first_in = row + 1
    for name, amounts in receipts:
        row += 1
        values(row, name, amounts)
    in_row = row = row + 1
    totals(in_row, "Total Receipts", lambda c: f"=SUM({c}{first_in + 1}:{c}{in_row})", sums["in"], sum(sums["in"]))
    row += 1
    ws.write(row, 0, "Payments", bold)
    first_out = row + 1
    for name, amounts in payments:
        row += 1
        values(row, name, amounts)
    out_row = row + 1
    net_row, borrow_row, close_row = out_row + 1, out_row + 2, out_row + 3
    totals(out_row, "Total Payments", lambda c: f"=SUM({c}{first_out + 1}:{c}{out_row})", sums["out"], sum(sums["out"]))
    totals(net_row, "Net Operating Cash Flow", lambda c: f"={c}{in_row + 1}-{c}{out_row + 1}", net, sum(net))
    values(borrow_row, "New Borrowing", borrowing)
    totals(close_row, "Closing Cash", lambda c: f"={c}{opening_row + 1}+{c}{net_row + 1}+{c}{borrow_row + 1}", closing)
    ws.write(opening_row, 0, "Opening Cash", bold)
    for w in range(WEEKS):
        ws.write_formula(opening_row, w + 1, "=$B$4" if w == 0 else f"={col(w)}{close_row + 1}", number, forecast.facts["opening_cash"] if w == 0 else closing[w - 1])
    ws.write(close_row + 2, 0, "Maturing debt is assumed to be replaced. New borrowing is on top of that.", note)
    ws.freeze_panes(top + 1, 1)

    rs = book.add_worksheet("Range and Borrowing")
    rs.write(0, 0, "Range and Borrowing Needed", title)
    rs.write(1, 0, f"In millions of dollars. Borrowing needed under these assumptions, to stay above the minimum with {a.confidence}% confidence in each week.", note)
    rs.write(2, 0, "Minimum Cash Balance", bold)
    rs.write(2, 2, a.minimum, yellow)
    for i, text in enumerate(("Week Of", "Closing Cash", "Lower End of 80% Range", "Upper End of 80% Range", f"Low Case at {a.confidence}% Confidence", "Borrowing Needed to Date", "Borrowing Needed This Week")):
        rs.write(4, i, text, head if i else head_left)
    rs.set_row(4, 45)
    rs.set_column(0, 6, 17, plain)
    needed = 0
    for w, week in enumerate(forecast.weeks):
        x, before = 5 + w, needed
        distance = round(r.closing[w] - r.safe[w])
        needed = max(before, a.minimum - (closing[w] - distance), 0)
        rs.write(x, 0, f"{week:%b} {week.day}, {week.year}", plain)
        rs.write_formula(x, 1, f"='13-Week Table'!{col(w + 1)}{close_row + 1}", number, closing[w])
        rs.write_formula(x, 2, f"=B{x + 1}-{round(r.closing[w] - r.low[w])}", number, closing[w] - round(r.closing[w] - r.low[w]))
        rs.write_formula(x, 3, f"=B{x + 1}+{round(r.high[w] - r.closing[w])}", number, closing[w] + round(r.high[w] - r.closing[w]))
        rs.write_formula(x, 4, f"=B{x + 1}-{distance}", number, closing[w] - distance)
        rs.write_formula(x, 5, f"=MAX({'0' if w == 0 else f'F{x}'},$C$3-E{x + 1})", number_bold, needed)
        rs.write_formula(x, 6, f"=F{x + 1}" if w == 0 else f"=F{x + 1}-F{x}", number, needed - before)
    rs.write(6 + WEEKS, 0, "The distance from closing cash to each end of the range comes from errors in past tests. The range is not a guarantee.", note)

    ns = book.add_worksheet("Assumptions")
    ns.set_column(0, 0, 110, f(text_wrap=True, valign="top"))
    ns.write(0, 0, "Assumptions", title)
    ns.write(1, 0, source, note)
    ns.write(3, 0, "Changes From the Base Case", bold)
    lines = changes or ["None. This is the saved forecast."]
    for i, text in enumerate(lines):
        ns.write(4 + i, 0, text)
    x = 5 + len(lines)
    ns.write(x, 0, "Settings and Notes", bold)
    for i, text in enumerate((f"Minimum cash balance of {a.minimum:,.0f} million dollars, and a {a.confidence}% chance of staying above it in each week.",
                              "Maturing debt is replaced. Extra borrowing does not add interest within the 13 weeks.",
                              "The range keeps the width it had in past tests, whatever the assumptions.",
                              "Source: US Treasury Fiscal Data, Daily Treasury Statement. This is an independent project. It is not connected to the US Treasury.")):
        ns.write(x + 1 + i, 0, text)
    for sheet in (ws, rs, ns):
        sheet.hide_gridlines(2)
        sheet.set_landscape()
        sheet.fit_to_pages(1, 0)
    book.close()
    return buffer.getvalue()
