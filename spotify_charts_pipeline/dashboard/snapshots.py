"""Read immutable chart snapshots without a connection to the live warehouse."""

import json
import re
from contextlib import contextmanager
from pathlib import Path

import duckdb


TABLES = (
    "dim_artist", "dim_country", "dim_song",
    "mart_artist_country_weekly_presence", "mart_song_chart_lifespan",
    "mart_songs_weekly",
)


class SnapshotUnavailable(Exception):
    """No validated chart snapshot is available."""


def current_snapshot(root):
    """Read the current pointer and verify its complete data generation."""
    try:
        root = Path(root)
        snapshot_id = json.loads((root / "latest.json").read_text())["snapshot_id"]
        if not isinstance(snapshot_id, str) or not re.fullmatch(r"[0-9a-f]{32}", snapshot_id):
            raise ValueError("Invalid snapshot identifier.")
        directory = root / "versions" / snapshot_id
        metadata = json.loads((directory / "manifest.json").read_text())
        if metadata["snapshot_id"] != snapshot_id or metadata["format_version"] != 1:
            raise ValueError("Invalid snapshot manifest.")
        if not all((directory / (table + ".parquet")).is_file() for table in TABLES):
            raise ValueError("The snapshot is incomplete.")
        return directory, metadata
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SnapshotUnavailable("No validated chart data is available yet.") from error


@contextmanager
def snapshot_connection(directory):
    """Open a private query engine over one immutable data generation."""
    with duckdb.connect(config={"threads": 2, "memory_limit": "512MB"}) as connection:
        for table in TABLES:
            path = str(Path(directory) / (table + ".parquet")).replace("'", "''")
            connection.execute(
                f'CREATE VIEW "{table}" AS SELECT * FROM read_parquet(\'{path}\')'
            )
        yield connection


def query(directory, sql, parameters=()):
    """Apply bound filter values and return the result as a DataFrame."""
    with snapshot_connection(directory) as connection:
        return connection.execute(sql, list(parameters)).fetchdf()
