-- 05 Build Daily Lines
-- Adds up each day by forecast line. Total rows and transfers between Treasury's own
-- accounts are left out. Debt keeps its own two lines.
--
-- Before February 14, 2023, most business tax payments sit in one line, "FTD's Received".
-- Table IV gives the split by tax. Table IV also counts taxes that agencies pay to Treasury
-- without moving cash, so those are taken out of withheld taxes. Any rounding left over
-- stays in withheld taxes, so the split always adds back to the cash received.

BEGIN;

-- Stop if this is opened in another database, because the next step replaces tables.
DO $$ BEGIN
    IF current_database() <> 'cash_forecast' THEN
        RAISE EXCEPTION 'Run this file in the cash_forecast database only.';
    END IF;
END $$;

DROP TABLE IF EXISTS clean.daily_line;

CREATE TABLE clean.daily_line AS
WITH mapped AS (
    SELECT f.record_date, f.transaction_type, m.line_name, sum(f.amount) AS amount
    FROM clean.daily_flow f
    JOIN clean.category_mapping m USING (transaction_type, category, detail)
    WHERE m.line_name NOT LIKE 'Excluded:%'
    GROUP BY f.record_date, f.transaction_type, m.line_name
), table_four AS (
    SELECT record_date::date AS record_date,
           sum(tax_deposit_today_amt::numeric) FILTER (WHERE tax_deposit_type = 'Corporation Income Taxes') AS corporate,
           sum(tax_deposit_today_amt::numeric) FILTER (WHERE tax_deposit_type = 'Excise Taxes')             AS excise,
           sum(tax_deposit_today_amt::numeric) FILTER (WHERE tax_deposit_type = 'Individual Income Taxes')  AS individual,
           sum(tax_deposit_today_amt::numeric) FILTER (WHERE tax_deposit_type LIKE 'Estate and Gift%')      AS estate
    FROM raw.federal_tax_deposits
    GROUP BY record_date
), split AS (
    SELECT m.record_date, m.transaction_type, v.line_name, v.amount
    FROM mapped m
    JOIN table_four t USING (record_date)
    CROSS JOIN LATERAL (VALUES
        ('Corporate Income Taxes',            t.corporate),
        ('Customs and Excise Taxes',          t.excise),
        ('Individual Taxes Not Withheld',     t.individual),
        ('Other Receipts',                    t.estate),
        ('Withheld Income and Payroll Taxes', m.amount - t.corporate - t.excise - t.individual - t.estate)
    ) AS v (line_name, amount)
    WHERE m.line_name = 'Split: Federal Tax Deposits'
), combined AS (
    SELECT * FROM mapped WHERE line_name <> 'Split: Federal Tax Deposits'
    UNION ALL
    SELECT * FROM split
)
SELECT record_date,
       CASE WHEN line_name IN ('Debt Issued', 'Debt Repaid') THEN 'Borrowing'
            WHEN transaction_type = 'Deposits' THEN 'Receipts' ELSE 'Payments' END AS section,
       line_name,
       sum(amount) AS amount
FROM combined
GROUP BY 1, 2, 3;
ALTER TABLE clean.daily_line ADD PRIMARY KEY (record_date, line_name);

COMMIT;
