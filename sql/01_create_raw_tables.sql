-- 01 Create Raw Tables
-- Database: cash_forecast
-- Holds each API table exactly as received. Every column is text, because the API returns text.
-- Safe to rerun: it rebuilds only the raw schema inside cash_forecast.

BEGIN;

-- Stop if this is opened in another database, because the next step replaces tables.
DO $$ BEGIN
    IF current_database() <> 'cash_forecast' THEN
        RAISE EXCEPTION 'Run this file in the cash_forecast database only.';
    END IF;
END $$;

DROP SCHEMA IF EXISTS raw CASCADE;
CREATE SCHEMA raw;

CREATE TABLE raw.deposits_withdrawals (
    record_date             text,
    account_type            text,
    transaction_type        text,
    transaction_catg        text,
    transaction_catg_desc   text,
    transaction_today_amt   text,
    transaction_mtd_amt     text,
    transaction_fytd_amt    text,
    table_nbr               text,
    table_nm                text,
    src_line_nbr            text,
    record_fiscal_year      text,
    record_fiscal_quarter   text,
    record_calendar_year    text,
    record_calendar_quarter text,
    record_calendar_month   text,
    record_calendar_day     text
);

CREATE TABLE raw.operating_cash_balance (
    record_date             text,
    account_type            text,
    close_today_bal         text,
    open_today_bal          text,
    open_month_bal          text,
    open_fiscal_year_bal    text,
    table_nbr               text,
    table_nm                text,
    sub_table_name          text,
    src_line_nbr            text,
    record_fiscal_year      text,
    record_fiscal_quarter   text,
    record_calendar_year    text,
    record_calendar_quarter text,
    record_calendar_month   text,
    record_calendar_day     text
);

-- Table IV before February 14, 2023
CREATE TABLE raw.federal_tax_deposits (
    record_date             text,
    tax_deposit_type        text,
    tax_deposit_type_desc   text,
    tax_deposit_today_amt   text,
    tax_deposit_mtd_amt     text,
    tax_deposit_fytd_amt    text,
    table_nbr               text,
    table_nm                text,
    sub_table_name          text,
    src_line_nbr            text,
    record_fiscal_year      text,
    record_fiscal_quarter   text,
    record_calendar_year    text,
    record_calendar_quarter text,
    record_calendar_month   text,
    record_calendar_day     text
);

-- Table IV from February 14, 2023
CREATE TABLE raw.inter_agency_tax_transfers (
    record_date             text,
    classification          text,
    today_amt               text,
    mtd_amt                 text,
    fytd_amt                text,
    table_nbr               text,
    table_nm                text,
    sub_table_name          text,
    src_line_nbr            text,
    record_fiscal_year      text,
    record_fiscal_quarter   text,
    record_calendar_year    text,
    record_calendar_quarter text,
    record_calendar_month   text,
    record_calendar_day     text
);

CREATE TABLE raw.category_mapping (
    transaction_type        text,
    category                text,
    detail                  text,
    line_name               text,
    hard_to_place           text,
    note                    text,
    first_seen              text,
    last_seen               text,
    total_millions          text
);

COMMIT;
