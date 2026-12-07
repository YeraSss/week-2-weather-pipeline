"""Task 2: Load. See SPEC.md."""
from pathlib import Path

import duckdb


def load_raw(con: duckdb.DuckDBPyConnection, raw_dir: str | Path) -> int:
    """Read every raw JSON file in raw_dir into the table `raw_weather` (one row per city per day),
    replacing the table if it exists. Return the number of rows. See SPEC.md, Task 2."""
    raise NotImplementedError
