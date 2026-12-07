"""Weather Pipeline: extract daily weather from the Open-Meteo API, load it into DuckDB,
transform it with SQL models, check it with data-quality tests, and export Parquet.
Weather data by Open-Meteo.com (CC BY 4.0)."""
