# Weather Pipeline: specification

An automated pipeline that answers: **"How did October 2026 weather compare in Karachi, Lahore and Islamabad?"** and can run every day without a person.

Data: **real** daily weather from the Open-Meteo Historical Weather API (free for non-commercial and educational use, no key). *Weather data by Open-Meteo.com, CC BY 4.0.* Settings (cities, coordinates, dates, timezone) are in `config.toml`.

```
API ──extract──► data/raw/*.json ──load──► raw_weather ──models──► stg_weather ──► mart_city_month ──► Parquet
                 (unchanged copy)          (DuckDB)                (clean, typed)    (one row per city per month)
                                                     checks/*.sql run here: any bad row stops the pipeline
```

*Diagram in words:* extract saves an unchanged copy of the API's JSON in `data/raw/`; load puts it into the DuckDB table `raw_weather`; the models build `stg_weather` (clean, typed) and `mart_city_month` (one row per city per month), saved as Parquet. The checks in `checks/*.sql` run after the models, and any bad row stops the pipeline.

The runner (`pipeline/run.py`) is given. Run everything with `python -m pipeline` (or `python -m pipeline --offline` to use the saved test data).

## Task 1: Extract (`pipeline/extract.py`)
`extract(city, lat, lon, start, end, raw_dir, timezone="Asia/Karachi")`
- Call `https://archive-api.open-meteo.com/v1/archive` with `requests.get(url, params=…, timeout=…)`. Parameters: `latitude`, `longitude`, `start_date`, `end_date`, `daily="temperature_2m_max,temperature_2m_min,precipitation_sum"`, `timezone`.
- Always set a **timeout**; call `raise_for_status()` so an API error stops the run.
- Save the JSON answer **unchanged** to `raw_dir / f"{city}_{start}_{end}.json"` (create the folder if needed) and return that path. Running it again overwrites the same file.

## Task 2: Load (`pipeline/load.py`)
`load_raw(con, raw_dir)` → number of rows
- Read every `*.json` file in `raw_dir`. The city is the part of the file name before the first `_`.
- Create **or replace** the table `raw_weather` with exactly these columns, in this order: `city, time, temperature_2m_max, temperature_2m_min, precipitation_sum` (names as in the API; no cleaning here).
- **Idempotent:** loading twice gives the same table (93 rows for the October data), never duplicates.

## Task 3: Mart model (`models/20_mart_city_month.sql`)
A `SELECT` from `stg_weather` (the staging model is given) with exactly these columns, one row per city per month:

| Column | Meaning |
|---|---|
| `city` | City name |
| `month` | `'YYYY-MM'` text, for example `'2026-10'` |
| `days` | Number of days with data |
| `avg_max_c`, `avg_min_c` | Average daily maximum and minimum temperature, **rounded to 1 decimal** |
| `total_rain_mm` | Total precipitation, rounded to 1 decimal |
| `rainy_days` | Days with **1 mm or more** of precipitation |
| `hottest_day`, `hottest_c` | The date with the highest maximum temperature, and that temperature |

## Task 4: Data-quality checks (`checks/*.sql`)
Each check is a `SELECT` that returns the **bad rows** from `stg_weather`; no rows means it passes. One is given (`unique_city_date.sql`). Add checks so that **each** of these problems stops the pipeline:
1. a missing value in any column;
2. a maximum temperature below the minimum;
3. negative precipitation (and, if you like, impossible temperatures);
4. a city that is not one of the 3 in `config.toml` (for example a misspelling);
5. a missing day for a city.

## Task 5: Schedule (`.github/workflows/pipeline.yml`)
A GitHub Actions workflow that:
- runs **every day** on a `schedule` (`cron`), and can be started by hand (`workflow_dispatch`);
- installs the requirements, runs `pytest`, then runs `python -m pipeline`;
- saves `data/marts/city_month.parquet` as a workflow **artifact**.

## Definition of done
- `pytest` passes (all 16 tests in `tests/test_pipeline.py`, which run offline).
- `python -m pipeline` works with your internet connection, and the workflow has run successfully at least once on GitHub (manual run is fine).
- Every line reviewed and explainable; no secrets; one commit per task.
