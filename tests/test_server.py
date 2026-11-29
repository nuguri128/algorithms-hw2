import http.client
import threading
import unittest
from urllib.parse import urlencode

from src.hash_table import HashTable
from src.server import create_server


class URLServerTests(unittest.TestCase):
    def setUp(self):
        self.server = create_server("127.0.0.1", 0)
        self.thread = threading.Thread(target=self.server.serve_forever)
        self.thread.start()
        self.host, self.port = self.server.server_address

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection(self.host, self.port, timeout=3)
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        result = response.status, response.getheaders(), response.read()
        connection.close()
        return result

    def post_url(self, url):
        return self.request(
            "POST",
            "/shorten",
            body=urlencode({"url": url}),
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )

    def test_home_form_and_short_url_redirect(self):
        status, headers, body = self.request("GET", "/")

        self.assertEqual(status, 200)
        self.assertIn(("Content-Type", "text/html; charset=utf-8"), headers)
        self.assertIn(b'<form method="post" action="/shorten">', body)
        self.assertIn(b'name="url"', body)

        status, _, body = self.post_url("https://example.com/a?x=1&y=2")
        self.assertEqual(status, 200)
        self.assertIn(b"http://127.0.0.1:", body)
        self.assertIn(b"/0", body)

        status, headers, _ = self.request("GET", "/0")
        self.assertEqual(status, 302)
        self.assertIn(("Location", "https://example.com/a?x=1&y=2"), headers)

    def test_duplicate_url_reuses_code_and_invalid_url_is_escaped(self):
        self.assertEqual(self.post_url("https://example.com")[0], 200)
        status, _, body = self.post_url("https://example.com")

        self.assertEqual(status, 200)
        self.assertEqual(body.count(b'href="http://127.0.0.1:'), 1)

        status, _, body = self.post_url('<script>alert("x")</script>')
        self.assertEqual(status, 400)
        self.assertIn(b"&lt;script&gt;", body)
        self.assertNotIn(b"<script>", body)

    def test_short_link_uses_forwarded_host_and_proto_headers(self):
        status, _, body = self.request(
            "POST",
            "/shorten",
            body=urlencode({"url": "https://example.com"}),
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "X-Forwarded-Host": "my-codespace.app.github.dev",
                "X-Forwarded-Proto": "https",
            },
        )

        self.assertEqual(status, 200)
        self.assertIn(
            b'href="https://my-codespace.app.github.dev/0"',
            body,
        )
        self.assertNotIn(b"http://127.0.0.1:", body)

    def test_table_shows_chained_nodes_links_and_horner_steps(self):
        urls_by_bucket = {}
        colliding_urls = None
        for index in range(500):
            url = f"https://example.com/{index}"
            bucket = HashTable._index_for(url, 97)
            if bucket in urls_by_bucket:
                colliding_urls = (urls_by_bucket[bucket], url)
                break
            urls_by_bucket[bucket] = url
        self.assertIsNotNone(colliding_urls)
        first_url, second_url = colliding_urls

        self.post_url(first_url)
        self.post_url(second_url)
        status, _, body = self.request("GET", "/table")

        self.assertEqual(status, 200)
        self.assertIn(b"Current hash table", body)
        self.assertIn(b"URL key:", body)
        self.assertIn(b"Short code:", body)
        self.assertIn(b"Short link:", body)
        self.assertIn(b"<details><summary>Horner hash calculation</summary>", body)
        self.assertIn(b"31", body)
        self.assertIn(b"head", body)
        self.assertIn("→".encode("utf-8"), body)
        self.assertIn(first_url.encode("ascii"), body)
        self.assertIn(second_url.encode("ascii"), body)
        self.assertIn(b"http://127.0.0.1:", body)

    def test_missing_and_invalid_routes_and_unsupported_methods(self):
        for path in ("/missing", "/bad!", "/nested/path", "/shorten", "/favicon.ico"):
            with self.subTest(path=path):
                self.assertEqual(self.request("GET", path)[0], 404)
        self.assertEqual(self.request("POST", "/")[0], 404)
        self.assertEqual(self.request("DELETE", "/")[0], 405)

    def test_non_utf8_form_is_rejected(self):
        status, _, body = self.request(
            "POST",
            "/shorten",
            body=b"url=%FF",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )

        self.assertEqual(status, 400)
        self.assertIn(b"Form must be UTF-8", body)

    def test_table_escapes_url_keys_and_link_attributes(self):
        url = "https://example.com/<script>?x=1&y=2"
        self.assertEqual(self.post_url(url)[0], 200)

        status, _, body = self.request("GET", "/table")

        self.assertEqual(status, 200)
        self.assertIn(b"&lt;script&gt;", body)
        self.assertIn(b"x=1&amp;y=2", body)
        self.assertNotIn(b"<script>", body)

    def test_table_shows_linear_probing_keys_and_horner_destinations(self):
        urls_by_bucket = {}
        colliding_urls = None
        for index in range(500):
            url = f"https://example.com/linear-{index}"
            bucket = HashTable._index_for(url, 97)
            if bucket in urls_by_bucket:
                colliding_urls = (urls_by_bucket[bucket], url)
                break
            urls_by_bucket[bucket] = url
        self.assertIsNotNone(colliding_urls)
        first_url, second_url = colliding_urls

        self.post_url(first_url)
        self.post_url(second_url)
        status, _, body = self.request("GET", "/table")
        rendered = body.decode("utf-8")
        home_bucket = HashTable._index_for(first_url, 97)

        self.assertEqual(status, 200)
        self.assertIn("Linear probing table", rendered)
        self.assertIn(f"<summary><code>{first_url}</code></summary>", rendered)
        self.assertIn(f"<summary><code>{second_url}</code></summary>", rendered)
        self.assertIn(
            f"Original bucket (Horner hash): <code>{home_bucket}</code>",
            rendered,
        )
        self.assertIn(
            f"Stored in bucket: <code>{(home_bucket + 1) % 97}</code>",
            rendered,
        )
        self.assertIn("Empty", rendered)


if __name__ == "__main__":
    unittest.main()
