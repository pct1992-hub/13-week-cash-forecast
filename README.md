# 13-Week Cash Forecast

By Peter Thompson

**[Open the Live App: 13-Week Cash Planner](https://pct1992-13-week-cash-forecast.streamlit.app)**

Change growth, payment timing, one-time items, the minimum balance, or borrowing, and see the new result. There is nothing to install and no login. The app goes to sleep when nobody has used it for a while. If you see a sleep message, click the button to wake it and wait about a minute.

> **Status: Draft. The Final Forecast Is Pending January Data.**
> The numbers below are a draft made on December 29, 2026, with data through December 24. The opening balance is a placeholder. The final forecast will be run on Monday, January 4, 2027, once the US Treasury publishes its December 31 cash statement. It will be saved here before any results for the first week are published, and it will not be changed after that.

This project builds a 13-week cash forecast the way a corporate finance or treasury team would: money in and money out by line, the balance each week, and how much borrowing is needed to stay above a minimum. The "company" is the US Treasury, because it publishes its deposits and withdrawals by category every business day.

This is an independent project. It is not connected to the US Treasury.

## Draft Result

**Without new borrowing, cash would fall from $850 billion to about $183 billion by April 2, 2027.** The 80% range is $65 billion to $299 billion. Staying above an $850 billion minimum with 90% confidence would take about $785 billion of new borrowing by then, under these assumptions.

Amounts are in billions of dollars. Weeks run Monday to Friday, from January 4 to April 2, 2027.

| Week Of | Cash In | Cash Out | Net Operating Cash Flow | Closing Cash Before New Borrowing | 80% Range | Borrowing Needed to Date |
| --- | ---: | ---: | ---: | ---: | :---: | ---: |
| January 4 | 136 | 166 | -30 | 820 | 794 to 848 | 56 |
| January 11 | 186 | 150 | 35 | 856 | 820 to 892 | 56 |
| January 18 | 129 | 105 | 24 | 880 | 836 to 924 | 56 |
| January 25 | 144 | 126 | 17 | 897 | 854 to 941 | 56 |
| February 1 | 124 | 266 | -141 | 756 | 699 to 812 | 151 |
| February 8 | 94 | 140 | -46 | 709 | 645 to 774 | 205 |
| February 15 | 115 | 220 | -105 | 605 | 530 to 677 | 320 |
| February 22 | 120 | 205 | -85 | 520 | 443 to 596 | 407 |
| March 1 | 136 | 277 | -140 | 380 | 290 to 467 | 560 |
| March 8 | 116 | 149 | -34 | 346 | 249 to 440 | 601 |
| March 15 | 147 | 158 | -11 | 336 | 234 to 436 | 616 |
| March 22 | 109 | 139 | -30 | 306 | 194 to 412 | 656 |
| March 29 | 147 | 270 | -122 | 183 | 65 to 299 | 785 |

**What the Draft Assumes**

- Opening cash of $850 billion, which is the Treasury's own estimate for the end of December, published November 2, 2026. The final forecast will use the reported December 31 balance.
- A minimum cash balance of $850 billion.
- Maturing debt is replaced. Borrowing needed is on top of that.
- Tax refunds repeat the same weeks of 2026, with no added growth. Letting the best-scoring model add growth would lower ending cash by about $46 billion. That version is saved next to the draft.
- Customs refunds, which have been mostly tariff refunds since May 2026, continue at the average of the last eight weeks.

The full forecast is in the [Excel workbook](forecasts/draft-2026-12-29/13_week_cash_forecast.xlsx). Change the opening cash or the minimum in the yellow cells, and the tables update.

## Forecast Versions

| Version | Date | Data Through | Status |
| --- | --- | --- | --- |
| [Draft](forecasts/draft-2026-12-29) | December 29, 2026 | December 24, 2026 | Saved |
| Final | January 4, 2027 | December 31, 2026 | Pending the Treasury's December 31 statement |

## The App: 13-Week Cash Planner

The [app](https://pct1992-13-week-cash-forecast.streamlit.app) opens on the saved forecast and lets anyone change it. It shows the lowest balance, the chance of falling below the minimum, and the borrowing needed.

| What You Can Change | How |
| --- | --- |
| Receipts and payments | Raise or lower any of the 16 lines by up to 50% |
| Timing | Move all or part of a line one to four weeks earlier or later |
| One-time items | Add up to five receipts or payments in any week |
| Cash policy | Set the minimum balance and how sure to be of staying above it |
| Borrowing | None, the Treasury's published plan spread evenly, or an amount for each week |

It also has ready-made cases, a chart of what changed line by line, a reset button, and an Excel download with working formulas. The app only reads saved results. It does not train models or download data.

To run it on your own computer: `pip install -r app/requirements.txt`, then `streamlit run app/streamlit_app.py`.

After a new forecast is saved, `python src/prepare_app.py final-2027-01-04` switches the app to it. The script stops if the app's numbers do not match the saved forecast.

## How It Maps to a Company

| US Treasury | A Company |
| --- | --- |
| Withheld taxes, individual and corporate taxes, customs | Customer collections |
| Federal salaries and military pay | Payroll |
| Medicare, Medicaid, and defense payments | Vendor payments |
| Social Security and veterans benefits | Fixed, scheduled obligations |
| Tax refunds | Customer refunds and rebates |
| Interest on Treasury securities | Interest on debt |
| Debt issued and repaid | Drawing on and repaying a credit line |
| Treasury General Account balance | Operating bank account |

The method carries over to a company. The numbers do not. The Treasury can borrow in ways no business can, and its cash balance is partly a policy choice.

## How Accurate It Was in Past Tests

The method was tested by standing at 28 past start dates, from August 2024 to September 2026, and forecasting the next 13 weeks with only the data known at the time. The start dates are four weeks apart, so many of the tests share weeks and are not fully separate.

| Measure | This Method | Same Period Last Year, Adjusted for Growth |
| --- | ---: | ---: |
| Average error in ending cash, week 4 | $27 billion | $42 billion |
| Average error in ending cash, week 8 | $51 billion | $71 billion |
| Average error in ending cash, week 13 | $77 billion | $110 billion |
| Lowest week called exactly | 79% | 68% |

- The 80% range held the result 82% of the time without customs refunds, and 76% of the time with them. The forecast range leaves out past surprises in customs refunds, so it is somewhat too narrow if they happen again.
- These tests used the best-scoring model for tax refunds. Repeating last year's refunds, as the draft does, scored about the same for that line: an average error of $7.1 billion, against $6.7 billion.

## How It Works

1. **Pull the data.** Python downloads four tables from the Treasury's free API and saves a dated copy.
2. **Clean it in SQL.** PostgreSQL removes total rows, separates debt, and maps 414 category names into 17 lines: 5 for receipts, 11 for payments, and 1 for net borrowing.
3. **Tie every week to the reported balance.** 1,106 of 1,108 weeks tie within $20 million of rounding. The other two, in February 2015 and February 2016, are gaps in the published data and are left as they are.
4. **Build a payment calendar.** Tax due dates, benefit dates, interest dates, and holidays explain much of the weekly movement.
5. **Forecast each line.** Each line uses the method with the lowest error in past tests: last year's pattern, a calendar regression, LightGBM, or ARIMA. Tax refunds and customs refunds are set by the assumptions above.
6. **Give a range.** Past errors are used to simulate 5,000 possible 13-week paths.
7. **Calculate the borrowing needed** to stay above the minimum in each week.

## The Data

- **Source:** US Treasury Fiscal Data, [Daily Treasury Statement](https://fiscaldata.treasury.gov/datasets/daily-treasury-statement/), downloaded December 29, 2026.
- **Coverage:** October 3, 2005 to December 24, 2026, about 495,000 rows of deposits and withdrawals. Amounts are in millions of dollars.
- The [category mapping](mapping/category_mapping.csv) shows where every original category went and marks the 22 that were hard to place.

## Limitations

1. New laws, government shutdowns, and debt limit rules can change cash quickly. The model cannot predict them.
2. Categories were regrouped to compare across years, so some older lines are approximate.
3. The forecast covers 13 weeks. It says nothing about long-term finances.
4. Balances are at the end of each week. The balance inside a week can be lower.
5. Amounts are rounded to the nearest million dollars.
6. A real company would also use its own invoices, orders, and payment terms. This data has no equivalent.
7. The range shows how wrong past forecasts were. It is not a guarantee.

## How to Run It

You need Python 3.13 and PostgreSQL with pgAdmin. The processed data is included, so you can skip to step 4 to rerun only the forecast.

1. Install the packages: `pip install -r requirements.txt`
2. Unzip the raw data: `python src/unzip_raw_data.py data/raw/2026-12-29`
3. Create a database named `cash_forecast`. Open the pgAdmin PSQL Tool, move to the project folder with `\cd`, and run the SQL files in order, starting with `\i sql/01_create_raw_tables.sql`.
4. Test the methods on past periods: `python src/backtest.py`, then `python src/score_backtest.py`
5. Make the forecast: `python src/make_forecast.py --opening 850000 --label my-forecast`
6. Build the workbook: `python src/build_workbook.py my-forecast`
7. Run the checks: `python -m pytest`

To start from newer data, run `python src/pull_treasury_data.py` and update the folder date in SQL file 02 and the row counts in SQL file 03.

## Project Layout

| Folder | What It Holds |
| --- | --- |
| `src` | Python code for the download, payment calendar, models, tests on past periods, forecast, and workbook |
| `sql` | Numbered SQL files, with their saved results in `sql/results` |
| `mapping` | Category mapping table |
| `data/raw` | Dated copy of the Treasury data, exactly as received, compressed |
| `data/processed` | Daily and weekly cash by line, and every past test |
| `forecasts` | Saved forecasts, one folder for each version |
| `app` | The 13-Week Cash Planner app and the small files it reads |
| `tests` | Automated checks of the calendar, data, models, saved forecasts, and app |

## Coming Next

- The final forecast on January 4, 2027
- A Power BI dashboard that tracks forecast against actual
- A report and a one-page summary
