"""Integration tests: run HiveBox as a real process against a fake openSenseMap.

HiveBox is started with ``python hivebox.py --serve`` and queried over HTTP.
Its upstream, openSenseMap, is replaced by a local HTTP server that returns
controlled sensor data, so the tests are reproducible and work offline.
"""

import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import unittest
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

import hivebox


ROOT = Path(__file__).resolve().parents[2]
BOX_IDS = (
    "5eba5fbad46fb8001b799786",
    "5c21ff8f919bf8001adf2488",
    "5ade1acf223bd80019a1011c",
)
STARTUP_TIMEOUT = 10


class FakeOpenSenseMap(BaseHTTPRequestHandler):
    """Serve ``GET /boxes/<id>/sensors`` from the ``responses`` mapping.

    A float value returns a fresh air temperature reading; an int value
    returns that HTTP error status instead.
    """

    responses: dict = {}

    def do_GET(self) -> None:  # pylint: disable=invalid-name
        """Return the configured response for the requested box."""
        match = re.fullmatch(r"/boxes/([0-9a-f]{24})/sensors", self.path)
        response = self.responses.get(match.group(1)) if match else None
        if response is None:
            self.send_error(404)
            return
        if isinstance(response, int):
            self.send_error(response)
            return
        created_at = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
        body = json.dumps({"sensors": [{
            "title": "Temperatur",
            "unit": "°C",
            "lastMeasurement": {
                "value": str(response),
                "createdAt": created_at.replace("+00:00", "Z"),
            },
        }]}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args) -> None:  # pylint: disable=redefined-builtin
        """Keep the test output quiet."""


def free_port() -> int:
    """Ask the OS for an unused TCP port."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def start_hivebox(port: int, **env: str) -> subprocess.Popen:
    """Start HiveBox as a separate process with the given environment."""
    return subprocess.Popen(  # pylint: disable=consider-using-with
        [sys.executable, "hivebox.py", "--serve", "--port", str(port)],
        cwd=ROOT,
        env={**os.environ, **env},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )


def request(url: str) -> tuple[int, str, bytes]:
    """GET a URL and return status, content type and body, also for errors."""
    try:
        with urlopen(url, timeout=10) as response:
            return response.status, response.headers["Content-Type"], response.read()
    except HTTPError as error:
        return error.code, error.headers["Content-Type"], error.read()


class HiveBoxIntegrationTests(unittest.TestCase):
    """Exercise the HTTP API of a running HiveBox process."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.fake = ThreadingHTTPServer(("127.0.0.1", 0), FakeOpenSenseMap)
        threading.Thread(target=cls.fake.serve_forever, daemon=True).start()

        port = free_port()
        cls.base_url = f"http://127.0.0.1:{port}"
        cls.process = start_hivebox(
            port,
            SENSEBOX_IDS=",".join(BOX_IDS),
            OPENSENSEMAP_URL=f"http://127.0.0.1:{cls.fake.server_port}",
        )
        cls.wait_until_ready()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.process.terminate()
        cls.process.wait(timeout=5)
        cls.process.stderr.close()
        cls.fake.shutdown()
        cls.fake.server_close()

    @classmethod
    def wait_until_ready(cls) -> None:
        """Poll /version until the server accepts connections."""
        deadline = time.monotonic() + STARTUP_TIMEOUT
        while time.monotonic() < deadline:
            if cls.process.poll() is not None:
                raise RuntimeError(f"HiveBox exited: {cls.process.stderr.read()}")
            try:
                request(f"{cls.base_url}/version")
                return
            except URLError:
                time.sleep(0.1)
        cls.process.kill()
        raise RuntimeError("HiveBox did not start in time")

    def get_json(self, path: str) -> tuple[int, dict]:
        """GET a path from HiveBox and decode the JSON body."""
        status, content_type, body = request(self.base_url + path)
        self.assertEqual(content_type, "application/json")
        return status, json.loads(body)

    def test_version(self):
        """Return the version of the running code."""
        self.assertEqual(self.get_json("/version"), (200, {"version": hivebox.VERSION}))

    def test_temperature_from_all_stations(self):
        """Average fresh readings from all configured stations."""
        FakeOpenSenseMap.responses = dict(zip(BOX_IDS, (12.0, 14.0, 16.0)))
        self.assertEqual(self.get_json("/temperature"), (200, {
            "average_temperature": 14.0,
            "status": "Good",
            "unit": "°C",
            "station_count": 3,
            "failed_station_count": 0,
            "partial": False,
        }))

    def test_temperature_with_failed_station(self):
        """Report a partial result when one station returns an error."""
        FakeOpenSenseMap.responses = dict(zip(BOX_IDS, (4.0, 6.0, 500)))
        self.assertEqual(self.get_json("/temperature"), (200, {
            "average_temperature": 5.0,
            "status": "Too Cold",
            "unit": "°C",
            "station_count": 2,
            "failed_station_count": 1,
            "partial": True,
        }))

    def test_temperature_when_all_stations_fail(self):
        """Return 502 when openSenseMap fails for every station."""
        FakeOpenSenseMap.responses = dict.fromkeys(BOX_IDS, 503)
        self.assertEqual(
            self.get_json("/temperature"),
            (502, {"error": "opensensemap_unavailable"}),
        )

    def test_metrics(self):
        """Expose Prometheus metrics in the text format."""
        status, content_type, body = request(f"{self.base_url}/metrics")
        self.assertEqual(status, 200)
        self.assertTrue(content_type.startswith("text/plain;"))
        self.assertIn(b"# TYPE process_cpu_seconds_total counter", body)

    def test_unknown_path(self):
        """Return 404 for paths that are not part of the API."""
        status, _, _ = request(f"{self.base_url}/unknown")
        self.assertEqual(status, 404)


class HiveBoxStartupTests(unittest.TestCase):
    """Verify that invalid configuration stops HiveBox at startup."""

    def assert_rejected(self, message: str, **env: str) -> None:
        """Start HiveBox with ``env`` and expect a usage error."""
        process = start_hivebox(free_port(), **env)
        try:
            _, stderr = process.communicate(timeout=STARTUP_TIMEOUT)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()
            self.fail("HiveBox started despite invalid configuration")
        self.assertEqual(process.returncode, 2)
        self.assertIn(message, stderr)

    def test_invalid_sensebox_ids(self):
        """Reject a selection that does not contain three senseBox IDs."""
        self.assert_rejected("SENSEBOX_IDS", SENSEBOX_IDS="abc")

    def test_invalid_opensensemap_url(self):
        """Reject upstream URLs that are not HTTP or HTTPS."""
        self.assert_rejected("OPENSENSEMAP_URL", OPENSENSEMAP_URL="file:///etc/passwd")


if __name__ == "__main__":
    unittest.main()
