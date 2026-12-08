"""Verify dashboard availability until a new snapshot becomes current."""

import json
import os
import time
import urllib.request
from datetime import datetime, timezone

from snapshots import current_snapshot, snapshot_connection


root = os.environ["DASHBOARD_DATA_DIR"]
directory, before = current_snapshot(root)
started = datetime.now(timezone.utc).isoformat()
checks = 0
timeout_seconds = int(os.environ.get("DASHBOARD_VALIDATION_TIMEOUT_SECONDS", "300"))
with snapshot_connection(directory) as reader:
    original_rows = reader.execute("SELECT COUNT(*) FROM mart_songs_weekly").fetchone()[0]
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        with urllib.request.urlopen("http://127.0.0.1:8501/_stcore/health", timeout=5) as response:
            if response.status != 200:
                raise AssertionError("The dashboard health check failed.")
        rows = reader.execute("SELECT COUNT(*) FROM mart_songs_weekly").fetchone()[0]
        if rows != original_rows:
            raise AssertionError("The previous snapshot changed during a refresh.")
        checks += 1
        _, after = current_snapshot(root)
        if after["snapshot_id"] != before["snapshot_id"]:
            print(json.dumps({
                "status": "passed",
                "started_at_utc": started,
                "finished_at_utc": datetime.now(timezone.utc).isoformat(),
                "health_and_query_checks": checks,
                "previous_snapshot": before["snapshot_id"],
                "current_snapshot": after["snapshot_id"],
                "previous_snapshot_rows": original_rows,
                "dbt_invocation_id": after["dbt_invocation_id"],
                "dbt_test_count": after["dbt_test_count"],
                "timeout_seconds": timeout_seconds,
            }, indent=2))
            break
        time.sleep(2)
    else:
        raise TimeoutError(f"No new snapshot appeared within {timeout_seconds} seconds.")
