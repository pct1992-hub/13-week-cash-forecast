-- 06 Check Brief Figures
-- Compares the load with the December 24, 2026 statement figures in the project brief.
-- "Reported" uses Treasury's own fiscal year totals. "Daily Sum" adds up every day since
-- October 1, 2026. Small gaps in the daily sum are rounding, because Treasury rounds
-- every line to the nearest million.

WITH brief (sort_order, line, brief_amount) AS (
    VALUES (1, 'Opening Cash, October 1, 2026',        984046),
           (2, 'Deposits, Excluding Debt Issued',     1358785),
           (3, 'Withdrawals, Excluding Debt Repaid',  2006972),
           (4, 'Net Operating Cash Flow',             -648187),
           (5, 'Debt Issued',                         8743948),
           (6, 'Debt Repaid',                         8202478),
           (7, 'Net Borrowing',                        541470),
           (8, 'Closing Cash, December 24, 2026',      877329)
), reported AS (
    SELECT sum(fiscal_year_to_date) FILTER (WHERE transaction_type = 'Deposits'    AND category = 'null')          AS all_in,
           sum(fiscal_year_to_date) FILTER (WHERE transaction_type = 'Withdrawals' AND category = 'null')          AS all_out,
           sum(fiscal_year_to_date) FILTER (WHERE transaction_type = 'Deposits'    AND category LIKE 'Public Debt%') AS issued,
           sum(fiscal_year_to_date) FILTER (WHERE transaction_type = 'Withdrawals' AND category LIKE 'Public Debt%') AS repaid
    FROM clean.daily_flow WHERE record_date = '2026-12-24'
), daily AS (
    SELECT sum(amount) FILTER (WHERE section = 'Receipts')        AS receipts,
           sum(amount) FILTER (WHERE section = 'Payments')        AS payments,
           sum(amount) FILTER (WHERE line_name = 'Debt Issued')   AS issued,
           sum(amount) FILTER (WHERE line_name = 'Debt Repaid')   AS repaid
    FROM clean.daily_line WHERE record_date >= '2026-10-01'
), balances AS (
    SELECT (SELECT opening_cash FROM clean.daily_balance WHERE record_date = '2026-10-01') AS opening,
           (SELECT closing_cash FROM clean.daily_balance WHERE record_date = '2026-12-24') AS closing
), results AS (
    SELECT v.*
    FROM reported r, daily d, balances b,
    LATERAL (VALUES
        (1, b.opening, b.opening),
        (2, r.all_in - r.issued, d.receipts),
        (3, r.all_out - r.repaid, d.payments),
        (4, (r.all_in - r.issued) - (r.all_out - r.repaid), d.receipts - d.payments),
        (5, r.issued, d.issued),
        (6, r.repaid, d.repaid),
        (7, r.issued - r.repaid, d.issued - d.repaid),
        (8, b.closing, b.closing)
    ) AS v (sort_order, reported_amount, daily_sum)
)
SELECT b.line                                 AS "Line",
       b.brief_amount                         AS "Brief",
       r.reported_amount                      AS "Reported",
       r.reported_amount - b.brief_amount     AS "Reported Less Brief",
       r.daily_sum                            AS "Daily Sum",
       r.daily_sum - b.brief_amount           AS "Daily Sum Less Brief",
       CASE WHEN r.reported_amount = b.brief_amount THEN 'OK' ELSE 'CHECK' END AS "Result"
FROM brief b JOIN results r USING (sort_order)
ORDER BY b.sort_order;
