"""Check refresh limits, authorization, and the dashboard client."""

import importlib.util
import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import refresh


SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "dashboard_refresh.py"
if not SCRIPT.exists():
    SCRIPT = Path("/publisher/dashboard_refresh.py")
SPEC = importlib.util.spec_from_file_location("dashboard_refresh", SCRIPT)
broker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(broker)
TOKEN = "test-secret-" + "a" * 32


class FakeBackend:
    def __init__(self):
        self.data = {"active_runs": [], "run": None}
        self.lock = threading.Lock()
        self.triggers = []

    @contextmanager
    def transaction(self, lock=False):
        if lock and not self.lock.acquire(blocking=False):
            raise broker.RefreshConflict("Another refresh request is in progress.")
        try:
            yield self
        finally:
            if lock:
                self.lock.release()

    def state(self):
        return self.data

    def trigger(self, start_date):
        self.triggers.append({"start_date": start_date, "dataset_version": "latest"})
        self.data = {
            "active_runs": [{"dag_id": "kaggle_to_raw", "state": "queued"}],
            "run": {
                "run_id": "dashboard_refresh__test",
                "requested_at": datetime.now(timezone.utc).isoformat(),
                "stage": "ingestion",
                "ingestion_state": "queued",
                "transform_state": None,
                "dataset_version": None,
            },
        }


class RefreshTests(unittest.TestCase):
    def setUp(self):
        self.backend = FakeBackend()
        self.service = broker.RefreshService(self.backend, "2026-01-01", 21600)

    def test_either_active_dag_blocks_a_refresh(self):
        for dag in broker.DAGS:
            self.backend.data["active_runs"] = [{"dag_id": dag, "state": "running"}]
            self.assertFalse(self.service.status()["can_refresh"])
            with self.assertRaises(broker.RefreshConflict):
                self.service.refresh()
        self.assertEqual(self.backend.triggers, [])

    def test_refresh_uses_the_configured_window_and_latest_version(self):
        result = self.service.refresh()
        self.assertEqual(self.backend.triggers, [
            {"start_date": "2026-01-01", "dataset_version": "latest"}
        ])
        self.assertTrue(result["active"])
        self.assertFalse(result["can_refresh"])

    def test_cooldown_survives_a_service_restart(self):
        self.service.refresh()
        self.backend.data["active_runs"] = []
        self.backend.data["run"]["stage"] = "success"
        restarted = broker.RefreshService(self.backend, "2026-01-01", 21600)
        self.assertGreater(restarted.status()["cooldown_seconds"], 21500)
        with self.assertRaises(broker.RefreshConflict):
            restarted.refresh()
        self.assertEqual(len(self.backend.triggers), 1)

    def test_cooldown_ends_after_the_persistent_request_time(self):
        self.service.refresh()
        self.backend.data["active_runs"] = []
        self.backend.data["run"]["requested_at"] = (
            datetime.now(timezone.utc) - timedelta(hours=7)
        ).isoformat()
        self.assertTrue(self.service.status()["can_refresh"])
        self.service.refresh()
        self.assertEqual(len(self.backend.triggers), 2)

    def test_concurrent_requests_create_one_run(self):
        barrier = threading.Barrier(5)
        results = []

        def request():
            barrier.wait()
            try:
                self.service.refresh()
                results.append("accepted")
            except broker.RefreshConflict:
                results.append("rejected")

        threads = [threading.Thread(target=request) for _ in range(5)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(results.count("accepted"), 1)
        self.assertEqual(len(self.backend.triggers), 1)

    def test_invalid_start_date_does_not_reach_airflow(self):
        with self.assertRaises(ValueError):
            broker.RefreshService(self.backend, "2026-99-01")


class HttpTests(unittest.TestCase):
    def setUp(self):
        self.backend = FakeBackend()
        self.service = broker.RefreshService(self.backend, "2026-01-01")
        self.server = broker.ThreadingHTTPServer(
            ("127.0.0.1", 0), broker.handler_type(self.service, TOKEN)
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = "http://127.0.0.1:" + str(self.server.server_port)
        self.environment = patch.dict(os.environ, {
            "DASHBOARD_REFRESH_URL": self.url,
            "DASHBOARD_REFRESH_TOKEN": TOKEN,
        })
        self.environment.start()

    def tearDown(self):
        self.environment.stop()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def test_client_reads_status_and_submits_an_explicit_refresh(self):
        self.assertTrue(refresh.refresh_status()["can_refresh"])
        self.assertEqual(refresh.request_refresh()["run"]["stage"], "ingestion")
        with self.assertRaisesRegex(refresh.RefreshUnavailable, "active"):
            refresh.request_refresh()

    def test_status_does_not_trigger_a_run(self):
        for _ in range(3):
            refresh.refresh_status()
        self.assertEqual(self.backend.triggers, [])

    def test_unauthorized_request_cannot_trigger_a_run(self):
        with patch.dict(os.environ, {"DASHBOARD_REFRESH_TOKEN": "z" * 32}):
            with self.assertRaisesRegex(refresh.RefreshUnavailable, "not authorized"):
                refresh.request_refresh()
        self.assertEqual(self.backend.triggers, [])

    def test_unconfirmed_or_parameterized_request_is_rejected(self):
        for body in ({}, {"confirm": True, "dataset_version": "1"}):
            request = urllib.request.Request(
                self.url + "/refresh", json.dumps(body).encode(),
                headers={"Authorization": "Bearer " + TOKEN},
            )
            with self.assertRaises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(request, timeout=3)
            self.assertEqual(error.exception.code, 400)
        self.assertEqual(self.backend.triggers, [])

    def test_missing_configuration_is_disabled(self):
        with patch.dict(os.environ, {"DASHBOARD_REFRESH_TOKEN": ""}):
            with self.assertRaisesRegex(refresh.RefreshUnavailable, "not configured"):
                refresh.refresh_status()


if __name__ == "__main__":
    unittest.main()
