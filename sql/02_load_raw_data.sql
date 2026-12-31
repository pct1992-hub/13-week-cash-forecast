-- 02 Load Raw Data
-- Database: cash_forecast
-- Run in the pgAdmin PSQL Tool (Tools > PSQL Tool), not the Query Tool, because \copy reads
-- files from your own computer. First move to the project folder with \cd, then run:
--   \i sql/02_load_raw_data.sql

BEGIN;

-- Stop if this is opened in another database, because the next step replaces tables.
DO $$ BEGIN
    IF current_database() <> 'cash_forecast' THEN
        RAISE EXCEPTION 'Run this file in the cash_forecast database only.';
    END IF;
END $$;

TRUNCATE raw.deposits_withdrawals, raw.operating_cash_balance, raw.federal_tax_deposits,
         raw.inter_agency_tax_transfers, raw.category_mapping;

\copy raw.deposits_withdrawals FROM 'data/raw/2026-12-29/deposits_withdrawals_operating_cash.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
\copy raw.operating_cash_balance FROM 'data/raw/2026-12-29/operating_cash_balance.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
\copy raw.federal_tax_deposits FROM 'data/raw/2026-12-29/federal_tax_deposits.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
\copy raw.inter_agency_tax_transfers FROM 'data/raw/2026-12-29/inter_agency_tax_transfers.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
\copy raw.category_mapping FROM 'mapping/category_mapping.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')

COMMIT;
