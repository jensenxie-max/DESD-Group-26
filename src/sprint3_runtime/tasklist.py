"""Serve the Sprint 3 Tasklist accessibility enhancement on a local demo URL."""
from contextlib import contextmanager
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit


_SCRIPT_PATH = "/tasklist/sprint3-stock-focus.js"
_SCRIPT_TAG = f'<script defer src="{_SCRIPT_PATH}"></script>'.encode()
_HOP_HEADERS = {"connection", "keep-alive", "proxy-authenticate",
                "proxy-authorization", "te", "trailer", "transfer-encoding", "upgrade"}


def _headers(items):
    items = list(items)
    excluded = _HOP_HEADERS | {
        token.strip().lower()
        for name, value in items if name.lower() == "connection"
        for token in value.split(",")
    }
    return [(name, value) for name, value in items if name.lower() not in excluded]


def _tasklist_handler(upstream_port):
    script = Path(__file__).with_name("tasklist_stock_focus.js").read_bytes()

    class Handler(BaseHTTPRequestHandler):
        def _relay(self):
            if (self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}"
                    or not self.path.startswith("/") or self.path.startswith("//")):
                self.send_error(400)
                return
            path = urlsplit(self.path)
            if path.path == _SCRIPT_PATH and self.command in ("GET", "HEAD"):
                self.send_response(200)
                self.send_header("Content-Type", "text/javascript; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(script)))
                self.end_headers()
                if self.command == "GET":
                    self.wfile.write(script)
                return

            document = (
                path.path == "/tasklist" or path.path.startswith("/tasklist/")
            ) and "text/html" in self.headers.get("Accept", "")
            headers = dict(_headers(self.headers.items()))
            if document:
                headers = {name: value for name, value in headers.items()
                           if name.lower() not in
                           {"accept-encoding", "if-none-match", "if-modified-since"}}
                headers["Accept-Encoding"] = "identity"

            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self.send_error(400)
                return
            if length < 0 or self.headers.get("Transfer-Encoding"):
                self.send_error(400)
                return

            connection = HTTPConnection("127.0.0.1", upstream_port, timeout=30)
            try:
                request_body = self.rfile.read(length) if length else None
                connection.request(self.command, self.path, body=request_body, headers=headers)
                response = connection.getresponse()
                body = response.read()
                response_headers = _headers(response.getheaders())
            except (OSError, HTTPException):
                self.send_error(502)
                return
            finally:
                connection.close()

            enhanced = (document and self.command == "GET" and response.status == 200
                        and response.getheader("Content-Type", "").startswith("text/html")
                        and response.getheader("Content-Encoding", "identity") == "identity"
                        and b"</head>" in body)
            if enhanced:
                body = body.replace(b"</head>", _SCRIPT_TAG + b"</head>", 1)

            self.send_response(response.status, response.reason)
            for name, value in response_headers:
                lower = name.lower()
                if (lower == "content-length" and self.command != "HEAD") or (
                    enhanced and lower in {"etag", "last-modified", "cache-control"}
                ):
                    continue
                self.send_header(name, value)
            if enhanced:
                self.send_header("Cache-Control", "no-store")
            if self.command != "HEAD" and response.status not in (204, 304):
                self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if self.command != "HEAD" and body:
                self.wfile.write(body)

        do_GET = do_HEAD = do_POST = do_PATCH = do_PUT = do_DELETE = do_OPTIONS = _relay

        def log_message(self, format, *args):
            # Task URLs contain task identifiers. The launcher does not need an access log.
            pass

    return Handler


@contextmanager
def demo_tasklist(base_url):
    upstream = urlsplit(base_url)
    if upstream.scheme != "http" or upstream.hostname not in {"127.0.0.1", "localhost"}:
        yield f"{upstream.scheme}://{upstream.netloc}/tasklist"
        return

    with ThreadingHTTPServer(("127.0.0.1", 0), _tasklist_handler(upstream.port or 80)) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/tasklist"
        finally:
            server.shutdown()
            thread.join()
