"""HiveBox command-line entry point and HTTP API."""

import argparse
import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


VERSION = "v0.0.1"


def print_version() -> None:
    """Print the version to the terminal."""
    print(VERSION)


class HiveBoxHandler(BaseHTTPRequestHandler):
    """Handle HTTP requests for HiveBox."""

    def do_GET(self) -> None:
        """Return the running version for GET /version."""
        if urlsplit(self.path).path != "/version":
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        body = json.dumps({"version": VERSION}).encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/json")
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

    with ThreadingHTTPServer((args.host, args.port), HiveBoxHandler) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
