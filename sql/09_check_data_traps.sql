-- 09 Check Data Traps
-- One query for each trap in the brief, plus checks for new ones. Amounts in millions.

-- Trap 1. Total rows mixed in with categories: when they appear
SELECT transaction_type AS "Type", category AS "Category", min(record_date) AS "First Date",
       max(record_date) AS "Last Date", count(*) AS "Rows"
FROM clean.daily_flow WHERE category = 'null' OR category LIKE 'Sub-Total%' GROUP BY 1, 2 ORDER BY 1, 2;

-- Trap 2. Debt share of all deposits by fiscal year
SELECT extract(year FROM record_date + interval '3 months')::int AS "Fiscal Year",
       round(100 * sum(amount) FILTER (WHERE line_name = 'Debt Issued')
           / sum(amount) FILTER (WHERE line_name = 'Debt Issued' OR section = 'Receipts'), 1) AS "Debt Percent of Deposits"
FROM clean.daily_line GROUP BY 1 ORDER BY 1;

-- Trap 3. Raw names against cleaned names
SELECT (SELECT count(*) FROM (SELECT DISTINCT transaction_type, transaction_catg, transaction_catg_desc FROM raw.deposits_withdrawals) a) AS "Raw Names",
       (SELECT count(*) FROM (SELECT DISTINCT transaction_type, category, detail FROM clean.daily_flow) b)                             AS "Names After Cleaning",
       (SELECT count(*) FROM clean.category_mapping WHERE hard_to_place)                                                              AS "Hard to Place";

-- Trap 4. Tax lines before and after February 14, 2023: same months, one year apart
SELECT line_name AS "Line",
       sum(amount) FILTER (WHERE record_date BETWEEN '2021-10-01' AND '2022-01-31') AS "Oct 2021 to Jan 2022",
       sum(amount) FILTER (WHERE record_date BETWEEN '2022-10-01' AND '2023-01-31') AS "Oct 2022 to Jan 2023",
       sum(amount) FILTER (WHERE record_date BETWEEN '2023-10-01' AND '2024-01-31') AS "Oct 2023 to Jan 2024",
       sum(amount) FILTER (WHERE record_date BETWEEN '2024-10-01' AND '2025-01-31') AS "Oct 2024 to Jan 2025"
FROM clean.daily_line WHERE section = 'Receipts' GROUP BY 1 ORDER BY 1;

-- Trap 5. First day with an empty closing balance column
SELECT min(record_date) AS "First Date With Empty Closing Column"
FROM raw.operating_cash_balance WHERE close_today_bal = 'null';

-- Trap 6. Negative amounts kept
SELECT count(*) AS "Negative Rows", sum(amount) AS "Total" FROM clean.daily_flow WHERE amount < 0;

-- Trap 7. Unclassified payments by fiscal year
SELECT extract(year FROM record_date + interval '3 months')::int AS "Fiscal Year",
       sum(amount) FILTER (WHERE line_name = 'Unclassified Payments') AS "Unclassified Payments",
       round(100 * sum(amount) FILTER (WHERE line_name = 'Unclassified Payments') / sum(amount), 1) AS "Percent of Payments"
FROM clean.daily_line WHERE section = 'Payments' GROUP BY 1 ORDER BY 1;

-- Trap 8. Months furthest from the same month a year earlier, as a guide to unusual periods
WITH m AS (
    SELECT date_trunc('month', record_date)::date AS month_start,
           sum(CASE section WHEN 'Receipts' THEN amount WHEN 'Payments' THEN -amount ELSE 0 END) AS net
    FROM clean.daily_line GROUP BY 1
)
SELECT month_start AS "Month", net AS "Net Operating Cash Flow",
       net - lag(net, 12) OVER (ORDER BY month_start) AS "Change From a Year Earlier"
FROM m ORDER BY abs(net - lag(net, 12) OVER (ORDER BY month_start)) DESC NULLS LAST LIMIT 20;

-- Trap 9. Customs payments and customs receipts by month since 2025
SELECT date_trunc('month', record_date)::date AS "Month",
       sum(amount) FILTER (WHERE transaction_type = 'Withdrawals' AND category LIKE 'DHS - Customs%') AS "Customs Payments",
       sum(amount) FILTER (WHERE transaction_type = 'Deposits'    AND category LIKE 'DHS - Customs%') AS "Customs Receipts"
FROM clean.daily_flow WHERE record_date >= '2025-01-01' GROUP BY 1 ORDER BY 1;

-- New 10. August 14, 2020: rows with the category in the account column
SELECT count(*) AS "Mislabeled Rows", sum(transaction_today_amt::numeric) AS "Total"
FROM raw.deposits_withdrawals WHERE account_type = 'Other Withdrawals';

-- New 11. Small items in the older "Other Withdrawals" list: share of rows of 50 million or more
SELECT extract(year FROM record_date + interval '3 months')::int AS "Fiscal Year", count(*) AS "Rows",
       round(100.0 * count(*) FILTER (WHERE abs(amount) >= 50) / count(*), 1) AS "Percent of Rows at 50 or More"
FROM clean.daily_flow
WHERE category = 'Other Withdrawals' AND detail <> 'Unclassified' GROUP BY 1 ORDER BY 1;
