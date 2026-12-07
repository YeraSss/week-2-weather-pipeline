"""Acceptance tests (offline: they use the saved API answers in tests/fixtures/raw).
Do not change these tests to make them pass: change the code."""
import json
import shutil
from pathlib import Path

import duckdb
import pytest

from pipeline.extract import extract
from pipeline.load import load_raw
from pipeline.run import QualityError, run_checks, run_models

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "raw"


@pytest.fixture()
def con():
    c = duckdb.connect()
    load_raw(c, FIXTURES)
    run_models(c)
    return c


# ---------- Task 1: extract ----------
class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        pass

    def json(self):
        return self.payload


def test_extract_saves_raw_json(tmp_path, monkeypatch):
    payload = json.loads((FIXTURES / "Karachi_2026-10-01_2026-10-31.json").read_text())
    seen = {}

    def fake_get(url, params=None, timeout=None):
        seen.update(url=url, params=params, timeout=timeout)
        return FakeResponse(payload)

    monkeypatch.setattr("pipeline.extract.requests.get", fake_get)
    path = extract("Karachi", 24.8607, 67.0011, "2026-10-01", "2026-10-31", tmp_path)
    assert path == tmp_path / "Karachi_2026-10-01_2026-10-31.json"
    assert json.loads(path.read_text()) == payload
    assert seen["url"] == "https://archive-api.open-meteo.com/v1/archive"
    assert seen["params"]["start_date"] == "2026-10-01" and seen["params"]["end_date"] == "2026-10-31"
    assert seen["params"]["daily"] == "temperature_2m_max,temperature_2m_min,precipitation_sum"
    assert seen["params"]["timezone"] == "Asia/Karachi"
    assert seen["timeout"] is not None


# ---------- Task 2: load ----------
def test_load_raw_rows_and_columns():
    c = duckdb.connect()
    assert load_raw(c, FIXTURES) == 93
    cols = [r[0] for r in c.execute("DESCRIBE raw_weather").fetchall()]
    assert cols == ["city", "time", "temperature_2m_max", "temperature_2m_min", "precipitation_sum"]
    assert c.execute("SELECT COUNT(DISTINCT city) FROM raw_weather").fetchone()[0] == 3


def test_load_is_idempotent():
    c = duckdb.connect()
    load_raw(c, FIXTURES)
    load_raw(c, FIXTURES)
    assert c.execute("SELECT COUNT(*) FROM raw_weather").fetchone()[0] == 93


# ---------- Task 3: mart model ----------
def test_staging_types(con):
    types = {r[0]: r[1] for r in con.execute("DESCRIBE stg_weather").fetchall()}
    assert types == {"city": "VARCHAR", "date": "DATE", "temp_max_c": "DOUBLE",
                     "temp_min_c": "DOUBLE", "precipitation_mm": "DOUBLE"}


EXPECTED = {
    # city: (avg_max_c, avg_min_c, total_rain_mm, rainy_days, hottest_day, hottest_c)
    "Islamabad": (27.6, 18.0, 30.5, 7, "2026-10-03", 32.2),
    "Karachi": (33.6, 25.2, 1.3, 0, "2026-10-22", 36.9),
    "Lahore": (30.1, 20.4, 37.1, 8, "2026-10-05", 34.6),
}


def test_mart_columns(con):
    cols = [r[0] for r in con.execute("DESCRIBE mart_city_month").fetchall()]
    assert cols == ["city", "month", "days", "avg_max_c", "avg_min_c", "total_rain_mm",
                    "rainy_days", "hottest_day", "hottest_c"]


@pytest.mark.parametrize("city", sorted(EXPECTED))
def test_mart_values(con, city):
    row = con.execute("SELECT month, days, avg_max_c, avg_min_c, total_rain_mm, rainy_days, "
                      "CAST(hottest_day AS VARCHAR), hottest_c FROM mart_city_month WHERE city = ?",
                      [city]).fetchone()
    assert row[0] == "2026-10" and row[1] == 31
    assert tuple(row[2:6]) == pytest.approx(EXPECTED[city][:4])
    assert row[6] == EXPECTED[city][4] and row[7] == pytest.approx(EXPECTED[city][5])


# ---------- Task 4: data-quality checks ----------
def test_checks_pass_on_clean_data(con):
    assert run_checks(con) is True


DEFECTS = {
    "duplicate row": "INSERT INTO stg_weather SELECT * FROM stg_weather LIMIT 1",
    "missing temperature": "UPDATE stg_weather SET temp_max_c = NULL WHERE date = DATE '2026-10-05' AND city = 'Lahore'",
    "max below min": "UPDATE stg_weather SET temp_max_c = temp_min_c - 1 WHERE date = DATE '2026-10-05' AND city = 'Lahore'",
    "negative rain": "UPDATE stg_weather SET precipitation_mm = -2 WHERE date = DATE '2026-10-05' AND city = 'Lahore'",
    "unknown city": "UPDATE stg_weather SET city = 'Lahor' WHERE date = DATE '2026-10-05' AND city = 'Lahore'",
    "missing day": "DELETE FROM stg_weather WHERE date = DATE '2026-10-05' AND city = 'Karachi'",
}


@pytest.mark.parametrize("defect", sorted(DEFECTS))
def test_checks_catch_defect(con, defect):
    con.execute(DEFECTS[defect])
    with pytest.raises(QualityError):
        run_checks(con)


# ---------- Task 5: schedule ----------
def test_workflow_is_scheduled():
    text = (ROOT / ".github" / "workflows" / "pipeline.yml").read_text()
    for word in ("schedule:", "cron:", "workflow_dispatch:", "pytest", "python -m pipeline"):
        assert word in text, f"workflow is missing: {word}"
