"""Shared fixtures. FIXTURES holds synthetic StatsBomb-shaped files in the landing layout."""

import threading
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures" / "statsbomb"


class FakeSource:
    """A local stand-in for raw.githubusercontent.com: serves <root>/<sha>/data/<path>.

    failures maps a request path to a list of planned answers, used first: an HTTP status code,
    or "short" for a response that closes before its announced Content-Length.
    """

    def __init__(self):
        self.roots: dict[str, Path] = {}  # commit sha -> directory in the landing layout
        self.failures: dict[str, list] = {}
        self.requests: Counter[str] = Counter()
        source = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                source.requests[self.path] += 1
                planned = source.failures.get(self.path)
                answer = planned.pop(0) if planned else None
                if answer == "short":
                    self.send_response(200)
                    self.send_header("Content-Length", "1000")
                    self.end_headers()
                    self.wfile.write(b"[")
                    return  # the server closes the connection: the body is incomplete
                if answer is not None:
                    self.send_error(answer)
                    return
                _, sha, _, relative = self.path.split("/", 3)
                path = source.roots.get(sha, Path("/nonexistent")) / relative
                if not path.is_file():
                    self.send_error(404)
                    return
                body = path.read_bytes()
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def data_requests(self) -> int:
        """Requests for events and lineups files."""
        return sum(n for p, n in self.requests.items() if "/events/" in p or "/lineups/" in p)


@pytest.fixture
def fake_source():
    source = FakeSource()
    thread = threading.Thread(target=source.server.serve_forever, daemon=True)
    thread.start()
    yield source
    source.server.shutdown()
    source.server.server_close()
