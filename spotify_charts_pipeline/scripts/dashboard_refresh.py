"""Accept restricted dashboard requests for a complete source refresh."""

import hmac
import json
import logging
import os
import uuid
from contextlib import contextmanager
from datetime import date, datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


DAGS = ("kaggle_to_raw", "dbt_transform")
RUN_PREFIX = "dashboard_refresh__"
LOCK_ID = 73219541
LOGGER = logging.getLogger(__name__)


class RefreshConflict(Exception):
    """The pipeline cannot accept another refresh request."""


def utc_now():
    return datetime.now(timezone.utc)


def make_status(state, cooldown, now=None):
    """Calculate the available action from persistent Airflow state."""
    now = now or utc_now()
    run = state.get("run")
    remaining = 0
    if run:
        requested = datetime.fromisoformat(run["requested_at"])
        remaining = max(0, int(cooldown - (now - requested).total_seconds()))
    active = bool(state["active_runs"])
    return {
        "active": active,
        "can_refresh": not active and remaining == 0,
        "cooldown_seconds": remaining,
        "active_runs": state["active_runs"],
        "run": run,
    }


class RefreshService:
    """Apply the same availability rules to status and refresh requests."""

    def __init__(self, backend, start_date, cooldown=21600):
        date.fromisoformat(start_date)
        self.backend = backend
        self.start_date = start_date
        self.cooldown = max(60, int(cooldown))

    def status(self):
        with self.backend.transaction() as transaction:
            return make_status(transaction.state(), self.cooldown)

    def refresh(self):
        with self.backend.transaction(lock=True) as transaction:
            status = make_status(transaction.state(), self.cooldown)
            if status["active"]:
                raise RefreshConflict("A pipeline run is active. Wait for that run to finish.")
            if status["cooldown_seconds"]:
                raise RefreshConflict("A recent refresh request is still within the refresh interval.")
            transaction.trigger(self.start_date)
            return make_status(transaction.state(), self.cooldown)


class AirflowTransaction:
    """Read run states and create one predefined ingestion run."""

    def __init__(self, session):
        self.session = session

    def state(self):
        from airflow.models.dagrun import DagRun
        from airflow.models.xcom import XCom

        self.session.expire_all()
        active = self.session.query(DagRun).filter(
            DagRun.dag_id.in_(DAGS), DagRun.state.in_(("queued", "running"))
        ).order_by(DagRun.execution_date.desc()).all()
        latest = self.session.query(DagRun).filter(
            DagRun.dag_id == DAGS[0], DagRun.run_id.startswith(RUN_PREFIX, autoescape=True)
        ).order_by(DagRun.execution_date.desc()).first()
        run = None
        if latest:
            transform_id = XCom.get_one(
                dag_id=DAGS[0], task_id="trigger_dbt_transform",
                run_id=latest.run_id, key="trigger_run_id", session=self.session,
            )
            transform = None
            if transform_id:
                transform = self.session.query(DagRun).filter(
                    DagRun.dag_id == DAGS[1], DagRun.run_id == transform_id,
                ).first()
            version = XCom.get_one(
                dag_id=DAGS[0], task_id="download_files",
                run_id=latest.run_id, key="dataset_version", session=self.session,
            )
            if latest.state == "failed" or (transform and transform.state == "failed"):
                stage = "failed"
            elif transform and transform.state == "success":
                stage = "success"
            elif transform or latest.state == "success":
                stage = "transform"
            else:
                stage = "ingestion"
            run = {
                "run_id": latest.run_id,
                "requested_at": latest.execution_date.isoformat(),
                "stage": stage,
                "ingestion_state": latest.state,
                "transform_state": transform.state if transform else None,
                "dataset_version": str(version) if version is not None else None,
            }
        return {
            "active_runs": [
                {"dag_id": item.dag_id, "state": item.state, "run_id": item.run_id}
                for item in active
            ],
            "run": run,
        }

    def trigger(self, start_date):
        from airflow.api.common.trigger_dag import trigger_dag
        from airflow.models.dag import DagModel

        dags = self.session.query(DagModel).filter(DagModel.dag_id.in_(DAGS)).all()
        if len(dags) != len(DAGS):
            raise RuntimeError("Both pipeline DAGs must exist before a data refresh.")
        for dag in dags:
            dag.is_paused = False
        self.session.flush()
        run_id = RUN_PREFIX + utc_now().strftime("%Y%m%dT%H%M%S%fZ") + "_" + uuid.uuid4().hex[:8]
        result = trigger_dag(
            dag_id=DAGS[0], run_id=run_id,
            conf={"start_date": start_date, "dataset_version": "latest"},
            replace_microseconds=False,
        )
        if result is None:
            raise RuntimeError("Airflow did not create the ingestion run.")


class AirflowBackend:
    """Serialize dashboard requests with a PostgreSQL transaction lock."""

    @contextmanager
    def transaction(self, lock=False):
        from airflow.utils.session import create_session
        from sqlalchemy import text

        with create_session() as session:
            if lock and not session.execute(
                text("SELECT pg_try_advisory_xact_lock(:key)"), {"key": LOCK_ID}
            ).scalar():
                raise RefreshConflict("Another refresh request is in progress.")
            yield AirflowTransaction(session)


def handler_type(service, token):
    """Create an authenticated handler without a general Airflow proxy."""

    class RefreshHandler(BaseHTTPRequestHandler):
        def log_message(self, format_string, *args):
            LOGGER.info("%s %s", self.command, self.path)

        def send_json(self, code, payload):
            body = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def authorized(self):
            if len(token) < 32:
                self.send_json(503, {"error": "Data refresh is not configured on this host."})
                return False
            supplied = self.headers.get("Authorization", "")
            if not hmac.compare_digest(supplied.encode("utf-8"), ("Bearer " + token).encode("utf-8")):
                self.send_json(401, {"error": "The refresh request is not authorized."})
                return False
            return True

        def do_GET(self):
            if self.path == "/health":
                self.send_json(200, {"status": "ok"})
            elif self.path != "/status":
                self.send_json(404, {"error": "Unknown refresh endpoint."})
            elif self.authorized():
                self.execute(service.status)

        def do_POST(self):
            if self.path != "/refresh":
                self.send_json(404, {"error": "Unknown refresh endpoint."})
                return
            if not self.authorized():
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length < 1 or length > 128:
                    raise ValueError()
                payload = json.loads(self.rfile.read(length))
                if payload != {"confirm": True}:
                    raise ValueError()
            except (ValueError, TypeError):
                self.send_json(400, {"error": "The refresh request needs explicit confirmation."})
                return
            self.execute(service.refresh, code=202)

        def execute(self, operation, code=200):
            try:
                self.send_json(code, operation())
            except RefreshConflict as error:
                self.send_json(409, {"error": str(error)})
            except Exception:
                LOGGER.exception("The refresh service could not complete the request.")
                self.send_json(503, {"error": "The refresh service cannot reach the pipeline. Try again later."})

    return RefreshHandler


def main():
    logging.basicConfig(level=logging.INFO)
    service = RefreshService(
        AirflowBackend(), os.environ.get("PIPELINE_START_DATE", "2025-01-01"),
        os.environ.get("DASHBOARD_REFRESH_COOLDOWN_SECONDS", "21600"),
    )
    server = ThreadingHTTPServer(
        ("0.0.0.0", 8090),
        handler_type(service, os.environ.get("DASHBOARD_REFRESH_TOKEN", "")),
    )
    server.serve_forever()


if __name__ == "__main__":
    main()
