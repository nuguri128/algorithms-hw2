import unittest
from unittest.mock import patch

from src.shortener import URLShortener


class URLShortenerTests(unittest.TestCase):
    def setUp(self):
        self.shortener = URLShortener()

    def test_first_code_and_distinct_urls_receive_increasing_codes(self):
        first = self.shortener.shorten("http://example.com")
        second = self.shortener.shorten("https://example.com")
        third = self.shortener.shorten("http://example.com/")

        self.assertEqual(first, "0")
        self.assertEqual(second, "1")
        self.assertEqual(third, "2")

    def test_duplicate_url_reuses_code_and_round_trips(self):
        code = self.shortener.shorten("http://example.com/path")

        self.assertEqual(
            self.shortener.shorten("http://example.com/path"),
            code,
        )
        self.assertEqual(self.shortener.expand(code), "http://example.com/path")

    def test_surrounding_whitespace_is_trimmed_but_other_text_is_preserved(self):
        code = self.shortener.shorten("  https://example.com/a?x=1  ")

        self.assertEqual(
            self.shortener.expand(code),
            "https://example.com/a?x=1",
        )

    def test_url_without_trailing_slash_is_distinct_from_url_with_slash(self):
        first = self.shortener.shorten("http://example.com")
        second = self.shortener.shorten("http://example.com/")

        self.assertNotEqual(first, second)

    def test_rejects_invalid_urls(self):
        invalid_urls = (
            "",
            "   ",
            "ftp://example.com",
            "example.com/path",
            "http://",
            "http://example .com",
        )
        for url in invalid_urls:
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    self.shortener.shorten(url)

    def test_accepts_uppercase_https_scheme(self):
        code = self.shortener.shorten("HTTPS://example.com")

        self.assertEqual(self.shortener.expand(code), "HTTPS://example.com")

    def test_accepts_url_at_maximum_length_and_rejects_longer_url(self):
        max_length_url = "http://x/" + "a" * (2048 - len("http://x/"))
        too_long_url = "http://x/" + "a" * (2049 - len("http://x/"))

        code = self.shortener.shorten(max_length_url)
        self.assertEqual(self.shortener.expand(code), max_length_url)
        with self.assertRaises(ValueError):
            self.shortener.shorten(too_long_url)

    def test_rejects_non_string_input(self):
        for url in (None, 42):
            with self.subTest(url=url):
                with self.assertRaises(TypeError):
                    self.shortener.shorten(url)

    def test_reserved_codes_are_skipped(self):
        with patch(
            "src.shortener.encode",
            side_effect=("table", "shorten", "2"),
        ) as encode:
            code = self.shortener.shorten("http://example.com")

        self.assertEqual(code, "2")
        self.assertEqual(encode.call_count, 3)
        self.assertEqual(self.shortener.expand(code), "http://example.com")

    def test_unknown_code_raises_key_error(self):
        with self.assertRaises(KeyError):
            self.shortener.expand("missing")

    def test_whitespace_trimmed_url_reuses_existing_code(self):
        code = self.shortener.shorten("http://example.com")

        self.assertEqual(self.shortener.shorten("  http://example.com  "), code)
        self.assertEqual(self.shortener.shorten("\thttp://example.com\n"), code)

    def test_rejects_tab_and_newline_inside_url(self):
        for url in ("http://example.com/a\tb", "http://example.com/a\nb"):
            with self.subTest(url=repr(url)):
                with self.assertRaises(ValueError):
                    self.shortener.shorten(url)

    def test_rejects_other_schemes_and_missing_hostname(self):
        for url in ("javascript:alert(1)", "mailto:a@example.com", "http:///path"):
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    self.shortener.shorten(url)

    def test_uses_custom_hash_table_not_dict_or_set(self):
        from src.hash_table import HashTable

        fields = list(vars(self.shortener).values())
        for value in fields:
            self.assertNotIsInstance(value, (dict, set))
        self.assertTrue(any(isinstance(v, HashTable) for v in fields))

    def test_code_after_reserved_skip_continues_sequence(self):
        with patch(
            "src.shortener.encode",
            side_effect=("table", "1", "2"),
        ):
            first = self.shortener.shorten("http://a.example")
            second = self.shortener.shorten("http://b.example")

        self.assertEqual((first, second), ("1", "2"))

if __name__ == "__main__":
    unittest.main()
