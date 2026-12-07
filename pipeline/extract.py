"""Task 1: Extract. See SPEC.md."""
from pathlib import Path

import requests

API_URL = "https://archive-api.open-meteo.com/v1/archive"
DAILY = "temperature_2m_max,temperature_2m_min,precipitation_sum"


def extract(city: str, lat: float, lon: float, start: str, end: str,
            raw_dir: str | Path, timezone: str = "Asia/Karachi") -> Path:
    """Ask the API for daily weather for one city and save the JSON answer, unchanged, to
    raw_dir / f"{city}_{start}_{end}.json". Return that path. See SPEC.md, Task 1."""
    raise NotImplementedError
