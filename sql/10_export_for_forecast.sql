-- 10 Export for the Forecast
-- Database: cash_forecast
-- Run in the pgAdmin PSQL Tool from the project folder, like file 02. It saves the two
-- files that the Python code reads. It changes nothing in the database.

\copy (SELECT record_date, section, line_name, amount FROM clean.daily_line ORDER BY record_date, line_name) TO 'data/processed/daily_line.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
\copy (SELECT * FROM report.weekly_cash ORDER BY week_start) TO 'data/processed/weekly_cash.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
