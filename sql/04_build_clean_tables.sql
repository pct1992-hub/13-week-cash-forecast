-- 04 Build Clean Tables
-- Turns text into dates and numbers, repairs known labeling problems, and keeps one
-- cash balance per day. Amounts are in millions of dollars. No amounts are changed.

BEGIN;

-- Stop if this is opened in another database, because the next step replaces tables.
DO $$ BEGIN
    IF current_database() <> 'cash_forecast' THEN
        RAISE EXCEPTION 'Run this file in the cash_forecast database only.';
    END IF;
END $$;

DROP SCHEMA IF EXISTS clean CASCADE;
CREATE SCHEMA clean;

CREATE TABLE clean.category_mapping AS
SELECT transaction_type, category, coalesce(detail, '') AS detail, line_name,
       hard_to_place = 'Yes' AS hard_to_place, note
FROM raw.category_mapping;
ALTER TABLE clean.category_mapping ADD PRIMARY KEY (transaction_type, category, detail);

CREATE TABLE clean.daily_flow AS
WITH typed AS (
    SELECT record_date::date                                          AS record_date,
           src_line_nbr::int                                          AS source_line,
           account_type,
           transaction_type,
           -- From 2005 to 2010 this one item carried its own balance in its name, which created
           -- hundreds of different names for the same thing.
           regexp_replace(transaction_catg, '^(Change in Balance of Uncollected Funds).*', '\1') AS category,
           CASE WHEN transaction_catg_desc = 'null' THEN '' ELSE transaction_catg_desc END        AS detail,
           transaction_today_amt::numeric                             AS amount,
           transaction_fytd_amt::numeric                              AS fiscal_year_to_date
    FROM raw.deposits_withdrawals
)
SELECT record_date, source_line, transaction_type,
       -- On August 14, 2020, nine rows have the category in the account column. Put it back.
       CASE WHEN account_type = 'Other Withdrawals' THEN 'Other Withdrawals' ELSE category END AS category,
       CASE WHEN account_type = 'Other Withdrawals' THEN category ELSE detail END              AS detail,
       amount, fiscal_year_to_date
FROM typed;
ALTER TABLE clean.daily_flow ADD PRIMARY KEY (record_date, source_line);

-- One opening and one closing balance per day, summed across the accounts Treasury held.
CREATE TABLE clean.daily_balance AS
SELECT record_date::date AS record_date,
       sum(open_today_bal::numeric)                      AS opening_cash,
       sum(nullif(close_today_bal, 'null')::numeric)     AS closing_cash
FROM raw.operating_cash_balance
WHERE record_date < '2022-04-18'
GROUP BY record_date
UNION ALL
-- From April 18, 2022, the closing balance is its own row, in the opening balance column.
SELECT record_date::date,
       max(open_today_bal::numeric) FILTER (WHERE account_type LIKE '%Opening Balance'),
       max(open_today_bal::numeric) FILTER (WHERE account_type LIKE '%Closing Balance')
FROM raw.operating_cash_balance
WHERE record_date >= '2022-04-18'
GROUP BY record_date;
ALTER TABLE clean.daily_balance ADD PRIMARY KEY (record_date);

COMMIT;

-- Every name in the data must have a line. Expected result: no rows.
SELECT DISTINCT f.transaction_type, f.category, f.detail AS "Names With No Line"
FROM clean.daily_flow f
LEFT JOIN clean.category_mapping m USING (transaction_type, category, detail)
WHERE m.line_name IS NULL;
