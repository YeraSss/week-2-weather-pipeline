-- Staging model (given as an example): clean names, proper types, one row per city per day.
SELECT
    city,
    CAST(time AS DATE)                     AS date,
    CAST(temperature_2m_max AS DOUBLE)     AS temp_max_c,
    CAST(temperature_2m_min AS DOUBLE)     AS temp_min_c,
    CAST(precipitation_sum AS DOUBLE)      AS precipitation_mm
FROM raw_weather
