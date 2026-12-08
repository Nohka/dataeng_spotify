"""Call the internal refresh service without Airflow or Docker credentials."""

import json
import os
import urllib.error
import urllib.request


class RefreshUnavailable(Exception):
    """The dashboard cannot start or inspect a source refresh."""


def _request(path, body=None):
    url = os.environ.get("DASHBOARD_REFRESH_URL", "").rstrip("/")
    token = os.environ.get("DASHBOARD_REFRESH_TOKEN", "")
    if not url or len(token) < 32:
        raise RefreshUnavailable("Data refresh is not configured on this host.")
    request = urllib.request.Request(
        url + path,
        data=json.dumps(body).encode("utf-8") if body is not None else None,
        headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=45 if body is not None else 10) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        try:
            detail = json.loads(error.read()).get("error")
        except (ValueError, UnicodeError):
            detail = None
        raise RefreshUnavailable(detail or "The pipeline rejected the refresh request.") from error
    except (OSError, ValueError) as error:
        raise RefreshUnavailable("The refresh service is unavailable. Try again later.") from error


def refresh_status():
    """Read refresh progress without a side effect."""
    return _request("/status")


def request_refresh():
    """Request the latest Kaggle data after an explicit button action."""
    return _request("/refresh", {"confirm": True})
