-- 07 Build Weekly Cash
-- Weeks run Monday to Friday. Opening cash is the first business day's opening balance and
-- closing cash is the last business day's closing balance.

BEGIN;

-- Stop if this is opened in another database, because the next step replaces tables.
DO $$ BEGIN
    IF current_database() <> 'cash_forecast' THEN
        RAISE EXCEPTION 'Run this file in the cash_forecast database only.';
    END IF;
END $$;

DROP SCHEMA IF EXISTS report CASCADE;
CREATE SCHEMA report;

CREATE VIEW report.weekly_line AS
SELECT date_trunc('week', record_date)::date AS week_start, section, line_name, sum(amount) AS amount
FROM clean.daily_line
GROUP BY 1, 2, 3;

CREATE VIEW report.weekly_cash AS
WITH flows AS (
    SELECT week_start,
           sum(amount) FILTER (WHERE section = 'Receipts')      AS cash_in,
           sum(amount) FILTER (WHERE section = 'Payments')      AS cash_out,
           sum(amount) FILTER (WHERE line_name = 'Debt Issued') AS debt_issued,
           sum(amount) FILTER (WHERE line_name = 'Debt Repaid') AS debt_repaid
    FROM report.weekly_line GROUP BY week_start
), balances AS (
    SELECT date_trunc('week', record_date)::date                       AS week_start,
           count(*)                                                    AS business_days,
           max(record_date)                                            AS last_day,
           (array_agg(opening_cash ORDER BY record_date))[1]           AS opening_cash,
           (array_agg(closing_cash ORDER BY record_date DESC))[1]      AS closing_cash
    FROM clean.daily_balance GROUP BY 1
)
SELECT b.week_start, b.last_day, b.business_days, b.opening_cash,
       f.cash_in, f.cash_out,
       f.cash_in - f.cash_out                                AS net_operating_cash_flow,
       f.debt_issued - f.debt_repaid                         AS net_borrowing,
       b.opening_cash + f.cash_in - f.cash_out
           + f.debt_issued - f.debt_repaid                   AS calculated_closing_cash,
       b.closing_cash                                        AS reported_closing_cash,
       b.closing_cash - (b.opening_cash + f.cash_in - f.cash_out
           + f.debt_issued - f.debt_repaid)                  AS difference
FROM balances b JOIN flows f USING (week_start);

COMMIT;

SELECT week_start               AS "Week Starting",
       last_day                 AS "Last Day",
       opening_cash             AS "Opening Cash",
       cash_in                  AS "Cash In",
       cash_out                 AS "Cash Out",
       net_operating_cash_flow  AS "Net Operating Cash Flow",
       net_borrowing            AS "Net Borrowing",
       calculated_closing_cash  AS "Calculated Closing Cash",
       reported_closing_cash    AS "Reported Closing Cash",
       difference               AS "Difference"
FROM report.weekly_cash
ORDER BY week_start DESC
LIMIT 13;
