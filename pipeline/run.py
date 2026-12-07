"""The pipeline runner (given: you do not need to change it).

Models: every .sql file in models/, in name order, becomes a table named after the file
without its number prefix:  models/10_stg_weather.sql  ->  table stg_weather.
Checks: every .sql file in checks/ is a query that returns the BAD rows. If any check returns
rows, the run stops with a QualityError that names the check.
"""
import re
import shutil
import sys
import tomllib
from pathlib import Path

import duckdb

from .extract import extract
from .load import load_raw

ROOT = Path(__file__).resolve().parent.parent


class QualityError(Exception):
    pass


def run_models(con, models_dir=ROOT / "models"):
    for path in sorted(Path(models_dir).glob("*.sql")):
        table = re.sub(r"^\d+_", "", path.stem)
        con.execute(f"CREATE OR REPLACE TABLE {table} AS {path.read_text()}")


def run_checks(con, checks_dir=ROOT / "checks"):
    failed = []
    for path in sorted(Path(checks_dir).glob("*.sql")):
        bad = con.execute(path.read_text()).fetchall()
        if bad:
            failed.append(f"{path.stem}: {len(bad)} bad row(s), e.g. {bad[0]}")
    if failed:
        raise QualityError("Data-quality checks failed:\n  " + "\n  ".join(failed))
    return True


def main(argv):
    config = tomllib.loads((ROOT / "config.toml").read_text())
    raw_dir = ROOT / "data" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    if "--offline" in argv:
        for f in (ROOT / "tests" / "fixtures" / "raw").glob("*.json"):
            shutil.copy(f, raw_dir / f.name)
        print("Offline: copied the saved test data instead of calling the API")
    else:
        for city, (lat, lon) in config["cities"].items():
            print("Extract:", extract(city, lat, lon, config["start_date"], config["end_date"],
                                      raw_dir, config["timezone"]).name)
    con = duckdb.connect(str(ROOT / "data" / "weather.duckdb"))
    print("Load:", load_raw(con, raw_dir), "rows")
    run_models(con)
    try:
        run_checks(con)
    except QualityError as e:
        print(e)
        return 1
    out = ROOT / "data" / "marts"
    out.mkdir(parents=True, exist_ok=True)
    con.execute(f"COPY mart_city_month TO '{out / 'city_month.parquet'}' (FORMAT parquet)")
    print("All checks passed. Saved data/marts/city_month.parquet")
    print(con.execute("SELECT * FROM mart_city_month ORDER BY city").fetchall())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
