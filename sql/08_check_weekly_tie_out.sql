-- 08 Check Weekly Tie Out
-- Proof that opening cash + cash in - cash out + net borrowing equals the reported closing
-- cash in every week, and that each week opens where the last one closed.
-- Treasury rounds about 180 lines a day to the nearest million, so gaps of up to about
-- 25 million dollars a week are rounding.

-- A. Summary by calendar year (in millions)
WITH weeks AS (
    SELECT *, opening_cash - lag(reported_closing_cash) OVER (ORDER BY week_start) AS opening_gap
    FROM report.weekly_cash
)
SELECT coalesce(extract(year FROM last_day)::text, 'All Years')     AS "Year",
       count(*)                                                     AS "Weeks",
       count(*) FILTER (WHERE abs(difference) <= 25)                AS "Weeks That Tie",
       count(*) FILTER (WHERE abs(difference) > 25)                 AS "Weeks to Explain",
       max(abs(difference)) FILTER (WHERE abs(difference) <= 25)    AS "Largest Rounding Gap",
       count(*) FILTER (WHERE opening_gap <> 0)                     AS "Opening Not Equal to Prior Close"
FROM weeks
GROUP BY ROLLUP (extract(year FROM last_day))
ORDER BY 1;

-- B. Weeks that do not tie
SELECT week_start AS "Week Starting", calculated_closing_cash AS "Calculated Closing Cash",
       reported_closing_cash AS "Reported Closing Cash", difference AS "Difference"
FROM report.weekly_cash WHERE abs(difference) > 25 ORDER BY week_start;

-- C. The single days behind them
SELECT b.record_date AS "Date", b.closing_cash - b.opening_cash - f.net AS "Difference"
FROM clean.daily_balance b
JOIN (SELECT record_date, sum(CASE WHEN section = 'Payments' OR line_name = 'Debt Repaid' THEN -amount ELSE amount END) AS net
      FROM clean.daily_line GROUP BY 1) f USING (record_date)
WHERE abs(b.closing_cash - b.opening_cash - f.net) > 25 ORDER BY 1;

-- D. Treasury's own daily totals against its own balances, from April 18, 2022.
-- Expected result: zero days off by more than 1.
SELECT count(*) AS "Days Checked",
       count(*) FILTER (WHERE abs(b.closing_cash - b.opening_cash - t.net) > 1) AS "Days Off by More Than 1"
FROM clean.daily_balance b
JOIN (SELECT record_date, sum(CASE WHEN transaction_type = 'Deposits' THEN amount ELSE -amount END) AS net
      FROM clean.daily_flow WHERE category = 'null' GROUP BY 1) t USING (record_date);
