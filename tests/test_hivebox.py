"""Offline tests for the HiveBox HTTP API."""

import io
import json
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import URLError

import hivebox


FIXTURE = Path(__file__).parent / "fixtures" / "opensensemap_sensors.json"
MEASURED_AT = datetime(2026, 12, 2, 16, 58, 55, 572000, tzinfo=timezone.utc)


def get_raw(path):
    """Run a GET request through the handler using in-memory streams."""
    request = Mock()
    request.makefile.return_value = io.BytesIO(
        f"GET {path} HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n"
        .encode("ascii")
    )
    with patch.object(hivebox.HiveBoxHandler, "log_request"):
        hivebox.HiveBoxHandler(request, ("127.0.0.1", 0), Mock())
    response = b"".join(call.args[0] for call in request.sendall.call_args_list)
    headers, body = response.split(b"\r\n\r\n", 1)
    return int(headers.split()[1]), headers, body


def get(path):
    """Run a GET request and decode the JSON response body."""
    status, headers, body = get_raw(path)
    return status, headers, json.loads(body)


def reading(value, timestamp):
    """Build a station response containing one air temperature reading."""
    return [{
        "title": "Temperatur",
        "unit": "°C",
        "lastMeasurement": {"value": value, "createdAt": timestamp.isoformat()},
    }]


class HiveBoxTests(unittest.TestCase):
    """Verify the JSON contract of both endpoints without network access."""

    def temperature(self, stations, now):
        """Request the temperature with controlled stations and time."""
        with (
            patch("hivebox.fetch_sensors", side_effect=stations),
            patch("hivebox.datetime", wraps=datetime) as clock,
        ):
            clock.now.return_value = now
            status, _, body = get("/temperature")
        return status, body

    def test_version(self):
        """Verify that the version endpoint returns the version as JSON."""
        status, headers, body = get("/version")
        self.assertEqual(status, 200)
        self.assertIn(b"Content-Type: application/json", headers)
        self.assertEqual(body, {"version": hivebox.VERSION})

    def test_metrics(self):
        """Expose the default Prometheus metrics in the text format."""
        status, headers, body = get_raw("/metrics")
        self.assertEqual(status, 200)
        self.assertIn(b"Content-Type: text/plain;", headers)
        self.assertIn(b"# TYPE python_info gauge", body)
        self.assertIn(b"python_gc_objects_collected_total", body)

    def test_average_and_one_hour_boundary(self):
        """Include readings exactly one hour old and exclude older readings."""
        recorded = json.loads(FIXTURE.read_text(encoding="utf-8"))["sensors"]
        boundary = MEASURED_AT + timedelta(hours=1)
        stations = [recorded, reading("12.27", boundary), []]
        for elapsed, average, count in (
            (timedelta(0), 10, 2),
            (timedelta(milliseconds=1), 12.27, 1),
        ):
            with self.subTest(elapsed=elapsed):
                status, body = self.temperature(stations, boundary + elapsed)
                self.assertEqual(status, 200)
                self.assertEqual(body, {
                    "average_temperature": average,
                    "status": "Good",
                    "unit": "°C",
                    "station_count": count,
                    "failed_station_count": 0,
                    "partial": False,
                })

    def test_missing_data(self):
        """Return a null average when no station reports a temperature."""
        status, body = self.temperature([[], [], []], MEASURED_AT)
        self.assertEqual(status, 200)
        self.assertEqual(body, {
            "average_temperature": None,
            "status": None,
            "unit": "°C",
            "station_count": 0,
            "failed_station_count": 0,
            "partial": False,
        })

    def test_partial_result_distinguishes_stale_value_and_timeout(self):
        """Count the timeout as a failure and omit the stale reading."""
        stations = [
            reading("8", MEASURED_AT),
            reading("20", MEASURED_AT - timedelta(hours=2)),
            TimeoutError(),
        ]
        status, body = self.temperature(stations, MEASURED_AT)
        self.assertEqual(status, 200)
        self.assertEqual(body, {
            "average_temperature": 8,
            "status": "Too Cold",
            "unit": "°C",
            "station_count": 1,
            "failed_station_count": 1,
            "partial": True,
        })

    def test_status_boundaries(self):
        """Classify the average with closed boundaries at 10 and 37 °C."""
        for value, expected in (
            ("9.99", "Too Cold"),
            ("10", "Good"),
            ("10.5", "Good"),
            ("36.5", "Good"),
            ("37", "Good"),
            ("37.01", "Too Hot"),
        ):
            with self.subTest(value=value):
                status, body = self.temperature(
                    [reading(value, MEASURED_AT), [], []], MEASURED_AT
                )
                self.assertEqual(status, 200)
                self.assertEqual(body["status"], expected)

    def test_configured_api_url(self):
        """Accept HTTP(S) base URLs and reject everything else."""
        self.assertEqual(
            hivebox.configured_api_url(None), hivebox.DEFAULT_OPENSENSEMAP_URL
        )
        self.assertEqual(
            hivebox.configured_api_url("http://127.0.0.1:9000/"), "http://127.0.0.1:9000"
        )
        for value in ("file:///etc/passwd", "ftp://example.org", "http://", ""):
            with self.subTest(value=value), self.assertRaises(ValueError):
                hivebox.configured_api_url(value)

    def test_upstream_outage(self):
        """Return distinct responses for upstream unavailability and timeouts."""
        for error, status, code in (
            (URLError("unavailable"), 502, "opensensemap_unavailable"),
            (URLError(TimeoutError()), 504, "opensensemap_timeout"),
        ):
            with self.subTest(status=status):
                self.assertEqual(
                    self.temperature([error] * 3, MEASURED_AT),
                    (status, {"error": code}),
                )
