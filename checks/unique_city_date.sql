-- Check (given as an example): every city has at most one row per date.
-- A check returns the BAD rows. No rows = pass.
SELECT city, date, COUNT(*) AS n
FROM stg_weather
GROUP BY city, date
HAVING COUNT(*) > 1
