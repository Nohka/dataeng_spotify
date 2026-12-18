"""Publish chart data after a successful dbt build."""

import argparse
import json
import os
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

import duckdb


TABLES = (
    "dim_artist",
    "dim_country",
    "dim_song",
    "mart_artist_country_weekly_presence",
    "mart_song_chart_lifespan",
    "mart_songs_weekly",
)


def raw_connection_string(environment=None):
    """Quote the raw database settings for libpq."""
    environment = os.environ if environment is None else environment
    names = {
        "host": "RAW_DB_HOST",
        "dbname": "RAW_DB_NAME",
        "user": "RAW_DB_USER",
        "password": "RAW_DB_PASSWORD",
    }
    if any(name not in environment for name in names.values()):
        raise ValueError("Set all RAW_DB_* connection settings to read the daily chart view.")
    settings = {"port": "5432", **{key: environment[name] for key, name in names.items()}}
    return " ".join(
        key + "='" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"
        for key, value in settings.items()
    )


def latest_chart_date(connection):
    """Read the full daily chart date with a read-only raw attachment if necessary."""
    schemas = connection.execute(
        "SELECT table_schema FROM information_schema.tables "
        "WHERE table_name = 'int_charts_songs_daily'"
    ).fetchall()
    if len(schemas) != 1:
        raise ValueError("Expected one relation named int_charts_songs_daily.")
    schema = schemas[0][0].replace('"', '""')
    sql = f'SELECT MAX(chart_date) FROM "{schema}".int_charts_songs_daily'
    try:
        chart_date = connection.execute(sql).fetchone()[0]
    except duckdb.BinderException as error:
        if 'Catalog "raw" does not exist!' not in str(error):
            raise
        connection_string = raw_connection_string().replace("'", "''")
        connection.execute("LOAD postgres")
        try:
            connection.execute(
                f"ATTACH '{connection_string}' AS raw (TYPE postgres, READ_ONLY)"
            )
        except duckdb.Error:
            raise ValueError("Cannot attach the raw source for a read-only date query.") from None
        chart_date = connection.execute(sql).fetchone()[0]
    if chart_date is None:
        raise ValueError("The daily chart relation contains no chart dates.")
    return chart_date


def publish(warehouse, target, destination, dataset_version=None, dag_run_id=None):
    """Export six gold tables and atomically replace the current snapshot pointer."""
    warehouse, target, destination = map(Path, (warehouse, target, destination))
    results = json.loads((target / "run_results.json").read_text())
    manifest = json.loads((target / "manifest.json").read_text())
    invocation = results["metadata"]["invocation_id"]
    if invocation != manifest["metadata"]["invocation_id"]:
        raise ValueError("The dbt manifest and results belong to different runs.")
    nodes = results["results"]
    if not nodes or any(node["status"] not in {"success", "pass"} for node in nodes):
        raise ValueError("The dbt build did not pass. The current snapshot remains available.")
    models = {
        node["unique_id"].rsplit(".", 1)[-1]
        for node in nodes
        if node["unique_id"].startswith("model.") and node["status"] == "success"
    }
    if not set(TABLES).issubset(models):
        raise ValueError("The dbt build did not include all six gold tables.")
    if not any(node["unique_id"].startswith("test.") for node in nodes):
        raise ValueError("The dbt build contains no test results.")

    snapshot_id = uuid.uuid4().hex
    versions = destination / "versions"
    versions.mkdir(parents=True, exist_ok=True)
    pending = versions / (".pending-" + snapshot_id)
    pending.mkdir()
    pointer = destination / (".latest-" + snapshot_id + ".json")
    try:
        with duckdb.connect(str(warehouse), read_only=True) as connection:
            connection.execute("SET threads = 2")
            chart_date = latest_chart_date(connection)
            available = connection.execute(
                "SELECT table_schema, table_name FROM information_schema.tables "
                "WHERE table_type = 'BASE TABLE'"
            ).fetchall()
            counts = {}
            for table in TABLES:
                schemas = [schema for schema, name in available if name == table]
                if len(schemas) != 1:
                    raise ValueError(f"Expected one materialized table named {table}.")
                schema = schemas[0].replace('"', '""')
                qualified = f'"{schema}"."{table}"'
                counts[table] = connection.execute(
                    f"SELECT COUNT(*) FROM {qualified}"
                ).fetchone()[0]
                if counts[table] == 0:
                    raise ValueError(f"The table {table} contains no data.")
                output = str(pending / (table + ".parquet")).replace("'", "''")
                connection.execute(
                    f"COPY (SELECT * FROM {qualified}) TO '{output}' "
                    "(FORMAT PARQUET, COMPRESSION ZSTD)"
                )
        metadata = {
            "format_version": 1,
            "snapshot_id": snapshot_id,
            "published_at": datetime.now(timezone.utc).isoformat(),
            "dbt_generated_at": results["metadata"]["generated_at"],
            "dbt_invocation_id": invocation,
            "dag_run_id": dag_run_id,
            "dataset_version": dataset_version or None,
            "analysis_start_date": results.get("args", {}).get("vars", {}).get("start_date"),
            "latest_chart_date": str(chart_date),
            "table_rows": counts,
            "dbt_test_count": sum(
                node["unique_id"].startswith("test.") for node in nodes
            ),
        }
        (pending / "manifest.json").write_text(json.dumps(metadata, indent=2) + "\n")
        pending.rename(versions / snapshot_id)
        pointer.write_text(json.dumps({"snapshot_id": snapshot_id}) + "\n")
        os.replace(pointer, destination / "latest.json")
        return metadata
    finally:
        if pending.exists():
            shutil.rmtree(pending)
        pointer.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--warehouse", default=os.environ.get("DUCKDB_PATH"))
    parser.add_argument("--target", default=os.environ.get("DBT_TARGET_PATH"))
    parser.add_argument("--destination", default=os.environ.get("DASHBOARD_DATA_DIR"))
    parser.add_argument(
        "--dataset-version", default=os.environ.get("DASHBOARD_DATASET_VERSION")
    )
    parser.add_argument("--dag-run-id", default=os.environ.get("DASHBOARD_DAG_RUN_ID"))
    args = parser.parse_args()
    if not all((args.warehouse, args.target, args.destination)):
        parser.error("Set the warehouse, dbt target, and destination paths.")
    print(json.dumps(publish(
        args.warehouse, args.target, args.destination,
        args.dataset_version, args.dag_run_id,
    ), indent=2))
