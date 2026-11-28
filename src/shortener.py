"""In-memory URL shortener backed by the custom hash table."""

from urllib.parse import urlsplit

from src.base62 import encode
from src.hash_table import HashTable


class URLShortener:
    """Shorten validated HTTP(S) URLs and look up their original values."""

    _RESERVED_CODES = ("table", "shorten")

    def __init__(self):
        self._url_to_code = HashTable()
        self._code_to_url = HashTable()
        self._next_id = 0

    @staticmethod
    def _validate_url(url):
        if not isinstance(url, str):
            raise TypeError("url must be a string")

        normalized_url = url.strip()
        if not normalized_url:
            raise ValueError("url must not be empty")
        if any(character.isspace() for character in normalized_url):
            raise ValueError("url must not contain whitespace")
        if len(normalized_url) > 2048:
            raise ValueError("url must not exceed 2048 characters")

        try:
            parsed_url = urlsplit(normalized_url)
            hostname = parsed_url.hostname
        except ValueError as error:
            raise ValueError("url is invalid") from error

        if parsed_url.scheme.lower() not in ("http", "https"):
            raise ValueError("url scheme must be http or https")
        if not hostname:
            raise ValueError("url must include a hostname")
        return normalized_url

    def shorten(self, url):
        """Return the existing or newly assigned code for an HTTP(S) URL."""
        normalized_url = self._validate_url(url)
        if normalized_url in self._url_to_code:
            return self._url_to_code[normalized_url]

        while True:
            code = encode(self._next_id)
            self._next_id += 1
            if code not in self._RESERVED_CODES:
                break

        self._url_to_code[normalized_url] = code
        self._code_to_url[code] = normalized_url
        return code

    def expand(self, code):
        """Return the original URL for a previously assigned code."""
        return self._code_to_url[code]
