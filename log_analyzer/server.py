"""A tiny local web server: serves the dashboard and a JSON summary endpoint.

Uses only the standard library (http.server). The log file is re-read on every
request to /api/summary, so pressing "Refresh" in the dashboard picks up new lines.
"""
from __future__ import annotations

import json
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .analyzer import analyze_file
from .report import DASHBOARD_DIR


class DashboardHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, log_path: Path, top_n: int, **kwargs):
        # These must be set before super().__init__, which handles the request.
        self.log_path = log_path
        self.top_n = top_n
        super().__init__(*args, directory=str(DASHBOARD_DIR), **kwargs)

    def do_GET(self) -> None:
        if self.path.split("?", 1)[0] == "/api/summary":
            self._send_summary()
        else:
            super().do_GET()

    def _send_summary(self) -> None:
        try:
            body = json.dumps(analyze_file(self.log_path, top_n=self.top_n)).encode("utf-8")
            status = 200
        except OSError as exc:
            body = json.dumps({"error": f"Could not read log file: {exc}"}).encode("utf-8")
            status = 500

        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def serve(log_path: Path, host: str = "127.0.0.1", port: int = 8000,
          top_n: int = 10, open_browser: bool = False) -> None:
    handler = partial(DashboardHandler, log_path=log_path, top_n=top_n)
    server = ThreadingHTTPServer((host, port), handler)
    url = f"http://{host}:{port}/"

    print(f"Serving dashboard for {log_path} at {url}")
    print("Press Ctrl+C to stop.")
    if open_browser:
        webbrowser.open(url)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
