-- 03 Check Raw Load
-- Compares loaded rows with the row counts the API reported on the download date.
-- Expected result: every row says OK.

WITH expected (table_name, expected_rows, expected_first, expected_last) AS (
    VALUES ('deposits_withdrawals',       495249, '2005-10-03', '2026-12-24'),
           ('operating_cash_balance',      16890, '2005-10-03', '2026-12-24'),
           ('federal_tax_deposits',        47148, '2005-10-03', '2023-02-13'),
           ('inter_agency_tax_transfers',   3876, '2023-02-14', '2026-12-24')
), loaded AS (
    SELECT 'deposits_withdrawals' AS table_name, count(*) AS row_count,
           count(DISTINCT (record_date, src_line_nbr)) AS unique_rows,
           min(record_date) AS first_date, max(record_date) AS last_date
    FROM raw.deposits_withdrawals
    UNION ALL
    SELECT 'operating_cash_balance', count(*), count(DISTINCT (record_date, src_line_nbr)), min(record_date), max(record_date)
    FROM raw.operating_cash_balance
    UNION ALL
    SELECT 'federal_tax_deposits', count(*), count(DISTINCT (record_date, src_line_nbr)), min(record_date), max(record_date)
    FROM raw.federal_tax_deposits
    UNION ALL
    SELECT 'inter_agency_tax_transfers', count(*), count(DISTINCT (record_date, src_line_nbr)), min(record_date), max(record_date)
    FROM raw.inter_agency_tax_transfers
)
SELECT e.table_name     AS "Table",
       e.expected_rows  AS "Rows in the API",
       l.row_count      AS "Rows Loaded",
       l.unique_rows    AS "Unique Rows",
       l.first_date     AS "First Date",
       l.last_date      AS "Last Date",
       CASE WHEN l.row_count = e.expected_rows AND l.unique_rows = l.row_count
             AND l.first_date = e.expected_first AND l.last_date = e.expected_last
            THEN 'OK' ELSE 'CHECK' END AS "Result"
FROM expected e JOIN loaded l USING (table_name)
ORDER BY e.expected_rows DESC;
