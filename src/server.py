"""HTTP interface for the in-memory URL shortener."""

import argparse
import html
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from src.linear_probing import LinearProbingHashTable
from src.shortener import URLShortener


_BASE62_ALPHABET = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
_MAX_FORM_LENGTH = 65_536


def _page(title, content):
    escaped_title = html.escape(title)
    return (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{escaped_title}</title>\n"
        "<style>\n"
        "body{font:16px/1.5 system-ui,sans-serif;max-width:1100px;"
        "margin:2rem auto;padding:0 1rem;color:#202124}"
        "input[type=url]{box-sizing:border-box;width:min(100%,42rem);padding:.6rem}"
        "button{padding:.6rem 1rem;cursor:pointer}"
        ".error{color:#a40000}.bucket{border:1px solid #bbb;padding:1rem;"
        "margin:1rem 0;border-radius:.4rem}.chain{display:flex;align-items:stretch;"
        "gap:.5rem;overflow-x:auto}.node{border:1px solid #777;padding:.75rem;"
        "min-width:16rem;overflow-wrap:anywhere;border-radius:.4rem}"
        ".arrow{font-size:1.5rem;align-self:center}.node details{margin-top:.7rem}"
        "code{overflow-wrap:anywhere}.linear-grid{display:grid;"
        "grid-template-columns:repeat(auto-fill,minmax(12rem,1fr));gap:.5rem}"
        ".linear-cell{border:1px solid #bbb;padding:.5rem;min-height:4rem;"
        "overflow-wrap:anywhere}.linear-cell summary{cursor:pointer}"
        "</style>\n"
        "</head>\n"
        "<body>\n"
        f"{content}\n"
        "</body>\n"
        "</html>\n"
    )


def _url_form(value="", error=None):
    error_html = ""
    if error is not None:
        error_html = f'<p class="error">{html.escape(error)}</p>'
    return (
        f"{error_html}"
        '<form method="post" action="/shorten">'
        '<label for="url">URL to shorten</label><br>'
        f'<input id="url" name="url" type="url" required value="{html.escape(value, quote=True)}">'
        '<button type="submit">Shorten</button>'
        "</form>"
    )


def _horner_details(key, capacity, bucket_index):
    steps = [
        "<li>Start with <code>h = 0</code>.</li>",
    ]
    value = 0
    for character in key:
        code_point = ord(character)
        next_value = (31 * value + code_point) % capacity
        steps.append(
            "<li><code>h = (31 × "
            f"{value} + ord({html.escape(character)!r}) = {code_point}) "
            f"% {capacity} = {next_value}</code></li>"
        )
        value = next_value
    steps.append(
        f"<li>Bucket index: <code>{value}</code> "
        f"(matches bucket <code>{bucket_index}</code>).</li>"
    )
    return (
        "<details><summary>Horner hash calculation</summary>"
        f"<ol>{''.join(steps)}</ol></details>"
    )


def _table_page(shortener, host):
    table = shortener._url_to_code
    capacity = len(table._buckets)
    buckets = []

    for bucket_index, head in enumerate(table._buckets):
        nodes = []
        node = head
        while node is not None:
            key = node.key
            code = node.value
            short_link = f"{host}/{code}"
            nodes.append(
                '<article class="node">'
                f"<p><strong>URL key:</strong> <code>{html.escape(key)}</code></p>"
                f"<p><strong>Short code:</strong> <code>{html.escape(code)}</code></p>"
                f'<p><strong>Short link:</strong> <a href="{html.escape(short_link, quote=True)}">'
                f"{html.escape(short_link)}</a></p>"
                f"{_horner_details(key, capacity, bucket_index)}"
                "</article>"
            )
            node = node.next

        chain = (
            '<p class="empty">Empty bucket</p>'
            if not nodes
            else '<div class="chain">'
            + '<span class="arrow" aria-hidden="true">head →</span>'
            + '<span class="arrow" aria-hidden="true"> → </span>'.join(nodes)
            + '<span class="arrow" aria-hidden="true"> → null</span></div>'
        )
        buckets.append(
            f'<section class="bucket"><h2>Bucket {bucket_index}</h2>{chain}</section>'
        )

    return (
        "<h1>Current hash table</h1>"
        f"<p>{len(table)} URL(s) in {capacity} bucket(s).</p>"
        '<p><a href="/">Shorten another URL</a></p>'
        + "".join(buckets)
    )


def _linear_table_page(linear_table):
    capacity = len(linear_table._slots)
    cells = []
    for bucket_index, entry in enumerate(linear_table._slots):
        if entry is None:
            cell_content = "<p>Empty</p>"
        else:
            value = 0
            steps = ["<li>Start with <code>h = 0</code>.</li>"]
            for character in entry.key:
                code_point = ord(character)
                next_value = (31 * value + code_point) % capacity
                steps.append(
                    "<li><code>h = (31 × "
                    f"{value} + ord({html.escape(character)!r}) = {code_point}) "
                    f"% {capacity} = {next_value}</code></li>"
                )
                value = next_value
            key = html.escape(entry.key)
            cell_content = (
                "<details><summary><code>"
                f"{key}</code></summary>"
                f"<ol>{''.join(steps)}</ol>"
                f"<p>Original bucket (Horner hash): <code>{value}</code></p>"
                f"<p>Stored in bucket: <code>{bucket_index}</code></p>"
                "</details>"
            )
        cells.append(
            f'<div class="linear-cell"><strong>Bucket {bucket_index}</strong>'
            f"{cell_content}</div>"
        )

    return (
        "<h2>Linear probing table</h2>"
        f"<p>{len(linear_table)} URL(s) in {capacity} bucket(s). "
        "Select a URL key to view its Horner calculation and probe destination.</p>"
        f'<div class="linear-grid">{"".join(cells)}</div>'
    )


class _URLShortenerHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def create_server(host="0.0.0.0", port=8000, shortener=None):
    """Create an HTTP server, optionally using a supplied shortener instance."""
    app = shortener if shortener is not None else URLShortener()
    linear_table = LinearProbingHashTable()

    class RequestHandler(BaseHTTPRequestHandler):
        server_version = "URLShortener/1.0"

        def _send_html(self, status, title, content):
            body = _page(title, content).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _request_path(self):
            try:
                return urlsplit(self.path).path
            except ValueError:
                self._send_html(400, "Bad request", "<h1>Bad request</h1>")
                return None

        def _base_url_for_links(self):
            forwarded_host = self.headers.get("X-Forwarded-Host", "").split(",", 1)[0].strip()
            forwarded_proto = self.headers.get("X-Forwarded-Proto", "").split(",", 1)[0].strip()
            host = forwarded_host or self.headers.get("Host") or self.server.server_address[0]
            scheme = forwarded_proto or "http"
            return f"{scheme}://{host}"

        def do_GET(self):
            path = self._request_path()
            if path is None:
                return
            if path == "/":
                self._send_html(200, "URL shortener", "<h1>Shorten a URL</h1>" + _url_form())
                return
            if path == "/table":
                self._send_html(
                    200,
                    "Hash table",
                    _table_page(app, self._base_url_for_links())
                    + _linear_table_page(linear_table),
                )
                return
            if path.startswith("/") and path.count("/") == 1 and len(path) > 1:
                code = path[1:]
                if not code.isascii() or not all(
                    character in _BASE62_ALPHABET for character in code
                ):
                    self._send_html(404, "Not found", "<h1>Not found</h1>")
                    return
                try:
                    original_url = app.expand(code)
                except KeyError:
                    self._send_html(404, "Not found", "<h1>Short URL not found</h1>")
                    return
                self.send_response(302)
                self.send_header("Location", original_url)
                body = _page(
                    "Redirecting",
                    f'<p>Redirecting to <a href="{html.escape(original_url, quote=True)}">'
                    f"{html.escape(original_url)}</a>.</p>",
                ).encode("utf-8")
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            self._send_html(404, "Not found", "<h1>Not found</h1>")

        def do_POST(self):
            path = self._request_path()
            if path is None:
                return
            if path != "/shorten":
                self._send_html(404, "Not found", "<h1>Not found</h1>")
                return

            content_type = self.headers.get("Content-Type", "").split(";", 1)[0]
            if content_type.strip().lower() != "application/x-www-form-urlencoded":
                self._send_html(
                    400,
                    "Invalid form",
                    "<h1>Expected a URL-encoded form</h1>" + _url_form(),
                )
                return
            try:
                content_length = int(self.headers.get("Content-Length", ""))
            except ValueError:
                self._send_html(400, "Invalid form", "<h1>Invalid form length</h1>")
                return
            if content_length < 0:
                self._send_html(400, "Invalid form", "<h1>Invalid form length</h1>")
                return
            if content_length > _MAX_FORM_LENGTH:
                self._send_html(413, "Form too large", "<h1>Form too large</h1>")
                return
            try:
                form = parse_qs(
                    self.rfile.read(content_length).decode("utf-8"),
                    encoding="utf-8",
                    errors="strict",
                    keep_blank_values=True,
                )
            except UnicodeDecodeError:
                self._send_html(400, "Invalid form", "<h1>Form must be UTF-8</h1>")
                return
            url = form.get("url", [""])[0]
            try:
                code = app.shorten(url)
            except (TypeError, ValueError) as error:
                self._send_html(
                    400,
                    "Invalid URL",
                    "<h1>Could not shorten that URL</h1>"
                    + _url_form(url, str(error)),
                )
                return

            linear_table[app.expand(code)] = code
            short_link = f"{self._base_url_for_links()}/{code}"
            escaped_link = html.escape(short_link, quote=True)
            escaped_display = html.escape(short_link)
            self._send_html(
                200,
                "Short URL",
                "<h1>Your short link</h1>"
                f'<p><a href="{escaped_link}">{escaped_display}</a></p>'
                '<p><a href="/">Shorten another URL</a></p>',
            )

        def _method_not_allowed(self):
            body = _page("Method not allowed", "<h1>Method not allowed</h1>").encode(
                "utf-8"
            )
            self.send_response(405)
            self.send_header("Allow", "GET, POST")
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def __getattr__(self, name):
            if name.startswith("do_"):
                return self._method_not_allowed
            raise AttributeError(f"{type(self).__name__!s} has no attribute {name!r}")

    return _URLShortenerHTTPServer((host, port), RequestHandler)


def main():
    parser = argparse.ArgumentParser(description="Run the URL shortener web service.")
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    with create_server(args.host, args.port) as server:
        print(f"Serving URL shortener on http://{args.host}:{args.port}")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nStopping URL shortener.")


if __name__ == "__main__":
    main()
