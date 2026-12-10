"""HiveBox command-line entry point and HTTP API."""

import argparse
import json
import math
import os
import re
from datetime import datetime, timedelta, timezone
from http import HTTPStatus
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from statistics import mean
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import urlopen

from prometheus_client import CONTENT_TYPE_LATEST, REGISTRY, generate_latest


VERSION = "v0.0.1"
DEFAULT_SENSEBOX_IDS = (
    "5eba5fbad46fb8001b799786",
    "5c21ff8f919bf8001adf2488",
    "5ade1acf223bd80019a1011c",
)
DEFAULT_OPENSENSEMAP_URL = "https://api.opensensemap.org"
SENSEBOX_TIMEOUT = 3
MAX_READING_AGE = timedelta(hours=1)
TOO_COLD_BELOW = 10.0
TOO_HOT_ABOVE = 37.0


def print_version() -> None:
    """Print the version to the terminal."""
    print(VERSION)


def configured_station_ids(value: str | None) -> tuple[str, ...]:
    """Read three distinct station IDs from the deployment configuration."""
    if value is None:
        return DEFAULT_SENSEBOX_IDS
    ids = tuple(part.strip().lower() for part in value.split(","))
    if len(set(ids)) != 3 or len(ids) != 3 or any(
        re.fullmatch(r"[0-9a-f]{24}", box_id) is None for box_id in ids
    ):
        raise ValueError("SENSEBOX_IDS must contain three distinct senseBox IDs")
    return ids


def configured_api_url(value: str | None) -> str:
    """Read the openSenseMap base URL; only HTTP and HTTPS are allowed."""
    if value is None:
        return DEFAULT_OPENSENSEMAP_URL
    parts = urlsplit(value)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise ValueError("OPENSENSEMAP_URL must be an http:// or https:// URL")
    return value.rstrip("/")


def fetch_sensors(box_id: str, api_url: str) -> list:
    """Fetch the latest sensor readings for one station."""
    url = f"{api_url}/boxes/{box_id}/sensors"
    with urlopen(url, timeout=SENSEBOX_TIMEOUT) as response:
        payload = json.load(response)
    if not isinstance(payload, dict) or not isinstance(payload.get("sensors"), list):
        raise ValueError("Invalid openSenseMap sensor response")
    return payload["sensors"]


def station_temperature(sensors: list, now: datetime) -> float | None:
    """Return the newest eligible air temperature from one station."""
    oldest = now - MAX_READING_AGE
    latest = None
    temperature = None
    for sensor in sensors:
        if not isinstance(sensor, dict):
            continue
        if sensor.get("title") != "Temperatur" or sensor.get("unit") != "°C":
            continue
        reading = sensor.get("lastMeasurement")
        if not isinstance(reading, dict) or isinstance(reading.get("value"), bool):
            continue
        try:
            measured_at = datetime.fromisoformat(reading["createdAt"])
            value = float(reading["value"])
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        if measured_at.utcoffset() != timedelta(0) or not math.isfinite(value):
            continue
        if oldest <= measured_at <= now and (latest is None or measured_at > latest):
            latest = measured_at
            temperature = value
    return temperature


def temperature_status(average: float | None) -> str | None:
    """Classify the average temperature; boundaries count as Good."""
    if average is None:
        return None
    if average < TOO_COLD_BELOW:
        return "Too Cold"
    if average > TOO_HOT_ABOVE:
        return "Too Hot"
    return "Good"


def temperature_response(
    station_ids: tuple[str, ...], api_url: str
) -> tuple[HTTPStatus, dict]:
    """Aggregate available station readings and report failed requests."""
    readings = []
    failed = 0
    timed_out = 0
    sensor_lists = []
    for box_id in station_ids:
        try:
            sensor_lists.append(fetch_sensors(box_id, api_url))
        except URLError as error:
            failed += 1
            timed_out += isinstance(error.reason, TimeoutError)
        except TimeoutError:
            failed += 1
            timed_out += 1
        except (OSError, HTTPException, ValueError):
            failed += 1

    if not sensor_lists:
        if timed_out == failed:
            return HTTPStatus.GATEWAY_TIMEOUT, {"error": "opensensemap_timeout"}
        return HTTPStatus.BAD_GATEWAY, {"error": "opensensemap_unavailable"}

    now = datetime.now(timezone.utc)
    for sensors in sensor_lists:
        value = station_temperature(sensors, now)
        if value is not None:
            readings.append(value)

    average = mean(readings) if readings else None
    return HTTPStatus.OK, {
        "average_temperature": average,
        "status": temperature_status(average),
        "unit": "°C",
        "station_count": len(readings),
        "failed_station_count": failed,
        "partial": failed > 0,
    }


class HiveBoxHandler(BaseHTTPRequestHandler):
    """Handle HTTP requests for HiveBox."""

    station_ids = DEFAULT_SENSEBOX_IDS
    api_url = DEFAULT_OPENSENSEMAP_URL

    def do_GET(self) -> None:  # pylint: disable=invalid-name
        """Route requests to the version, temperature and metrics endpoints."""
        path = urlsplit(self.path).path
        if path == "/metrics":
            self.send_body(HTTPStatus.OK, generate_latest(REGISTRY), CONTENT_TYPE_LATEST)
            return
        if path == "/version":
            status, payload = HTTPStatus.OK, {"version": VERSION}
        elif path == "/temperature":
            status, payload = temperature_response(self.station_ids, self.api_url)
        else:
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        self.send_body(status, json.dumps(payload).encode("utf-8"), "application/json")

    def send_body(self, status: HTTPStatus, body: bytes, content_type: str) -> None:
        """Send a complete response with the given body and content type."""
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main() -> None:
    """Print the version or start the HTTP server."""
    parser = argparse.ArgumentParser(description="Run HiveBox.")
    parser.add_argument("--serve", action="store_true", help="Start the HTTP API.")
    parser.add_argument("--host", default="127.0.0.1", help="HTTP bind address.")
    parser.add_argument("--port", type=int, default=8080, help="HTTP port.")
    args = parser.parse_args()

    if not args.serve:
        print_version()
        return

    try:
        HiveBoxHandler.station_ids = configured_station_ids(os.getenv("SENSEBOX_IDS"))
        HiveBoxHandler.api_url = configured_api_url(os.getenv("OPENSENSEMAP_URL"))
    except ValueError as error:
        parser.error(str(error))

    with ThreadingHTTPServer((args.host, args.port), HiveBoxHandler) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
