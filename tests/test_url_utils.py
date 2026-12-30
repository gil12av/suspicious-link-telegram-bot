"""Tests for URL utilities"""
from unittest.mock import patch

import pytest
import requests

from core.config import config
from services.url_utils import (
    BlockedAddressError,
    PublicOnlySession,
    extract_urls,
    is_url,
    normalize_url,
    registrable_domain,
    resolve_url,
)


class TestExtractUrls:
    """Test URL extraction from text"""

    def test_extract_single_url(self):
        """Test extracting a single URL"""
        text = "Check this link: https://example.com"
        urls = extract_urls(text)
        assert urls == ["https://example.com"]

    def test_extract_multiple_urls(self):
        """Test extracting multiple URLs"""
        text = "First: https://example.com and second: http://test.org"
        urls = extract_urls(text)
        assert urls == ["https://example.com", "http://test.org"]

    def test_extract_bare_domain(self):
        """Test extracting bare domain names"""
        text = "Visit example.com for more info"
        urls = extract_urls(text)
        assert urls == ["example.com"]

    def test_extract_with_hebrew_text(self):
        """Test extracting URLs mixed with Hebrew text"""
        text = "בדוק את הקישור הזה: https://example.com איך זה נראה?"
        urls = extract_urls(text)
        assert urls == ["https://example.com"]

    def test_extract_no_urls(self):
        """Test that no URLs are extracted when none present"""
        text = "This is just plain text with no links"
        urls = extract_urls(text)
        assert urls == []

    def test_extract_url_with_spaces_removed(self):
        """Test that URLs with spaces are filtered out"""
        text = "Check https://example.com/page (some text)"
        urls = extract_urls(text)
        assert urls == ["https://example.com/page"]


class TestNormalizeUrl:
    """Test URL normalization"""

    def test_normalize_adds_https_scheme(self):
        """Test that bare domains get https scheme"""
        assert normalize_url("example.com") == "https://example.com"

    def test_normalize_adds_scheme_to_double_slash(self):
        """Test that // domains get scheme"""
        assert normalize_url("//example.com") == "https://example.com"

    def test_normalize_already_has_scheme(self):
        """Test that URLs with existing scheme are unchanged"""
        assert normalize_url("http://example.com") == "http://example.com"

    def test_normalize_idna_encoding(self):
        """Test IDNA encoding for international domains"""
        # Normalization encodes the hostname to ASCII (punycode) for safe transport
        assert normalize_url("пример.рф") == "https://xn--e1afmkfd.xn--p1ai"

    def test_normalize_removes_extra_slashes(self):
        """Test that extra slashes in path are cleaned"""
        assert normalize_url("https://example.com//path//") == "https://example.com/path"

    def test_normalize_strips_whitespace(self):
        """Test that whitespace is stripped"""
        assert normalize_url("  https://example.com  ") == "https://example.com"


class TestIsUrl:
    """Test URL detection"""

    def test_is_url_true(self):
        """Test that text with URLs returns True"""
        assert is_url("Check https://example.com") is True

    def test_is_url_false(self):
        """Test that text without URLs returns False"""
        assert is_url("Just plain text") is False


@pytest.mark.parametrize("text, expected", [
    ("https://evil.com?token=1", ["https://evil.com?token=1"]),
    ("https://evil.com:8080/login", ["https://evil.com:8080/login"]),
    ("evil.com:8080/login", ["evil.com:8080/login"]),
    ("http://185.22.1.9/login", ["http://185.22.1.9/login"]),
    ("185.22.1.9/login", ["185.22.1.9/login"]),
    ("https://paypal.com@evil.com/x", ["https://paypal.com@evil.com/x"]),
    ("see https://a.com/x, and (https://b.com/y).", ["https://a.com/x", "https://b.com/y"]),
    ("https://en.wikipedia.org/wiki/A_(b)", ["https://en.wikipedia.org/wiki/A_(b)"]),
    ("https://גוגל.co.il/a", ["https://גוגל.co.il/a"]),
    ("גוגל.co.il/a", ["גוגל.co.il/a"]),
    ("תיכנס ל-google.com עכשיו", ["google.com"]),
    ("חפש בgoogle.com", ["google.com"]),
    ("https://a.com/x https://a.com/x a.com/x", ["https://a.com/x"]),
    ("HTTPS://EVIL.COM/A", ["HTTPS://EVIL.COM/A"]),
])
def test_extracts_the_whole_link(text, expected):
    assert extract_urls(text) == expected


@pytest.mark.parametrize("text", [
    "report.pdf and main.py", "bob@gmail.com", "bob.smith@gmail.com",
    "version 1.2.3.4", "e.g. this", "https://", "שלום.מה נשמע",
])
def test_ignores_text_that_is_not_a_link(text):
    assert extract_urls(text) == []


def test_normalize_keeps_ipv6_brackets():
    assert normalize_url("http://[2606:4700::1111]:8080/a") == "http://[2606:4700::1111]:8080/a"


@pytest.mark.parametrize("host, expected", [
    ("www.google.co.il", "google.co.il"),
    ("example.com", "example.com"),
    ("someone.github.io", None),
    ("185.22.1.9", None),
])
def test_registrable_domain(host, expected):
    assert registrable_domain(host) == expected


def _response(url, status=200, location=None):
    response = requests.Response()
    response.status_code = status
    response.url = url
    response.request = requests.Request("GET", url).prepare()
    response._content = b""
    response._content_consumed = True
    if location:
        response.headers["location"] = location
    return response


def _fake_web(pages):
    """pages: url -> (status, location) or an exception"""
    def send(self, request, **kwargs):
        page = pages[request.url]
        if isinstance(page, Exception):
            page.request = request
            raise page
        return _response(request.url, *page)
    return send


def _lookup(addresses):
    def getaddrinfo(host, port):
        return [(None, None, None, "", (addresses.get(host, "93.184.216.34"), 0))]
    return getaddrinfo


class TestResolveUrl:
    def _resolve(self, url, pages, addresses=None):
        with patch("services.url_utils.socket.getaddrinfo", _lookup(addresses or {})), \
             patch("requests.adapters.HTTPAdapter.send", _fake_web(pages)):
            return resolve_url(url)

    def test_follows_redirects_and_keeps_every_hop(self):
        result = self._resolve("https://s.co/a", {
            "https://s.co/a": (302, "https://evil.com/login"),
            "https://evil.com/login": (200,),
        })
        assert result.final_url == "https://evil.com/login"
        assert result.num_redirects == 1
        assert result.hops == ["https://s.co/a", "https://evil.com/login"]

    def test_dead_link_is_unknown_not_zero(self):
        result = self._resolve("https://dead.com/", {"https://dead.com/": requests.ConnectionError()})
        assert result.num_redirects is None

    def test_redirect_to_dead_site_still_reports_where_it_led(self):
        result = self._resolve("https://s.co/a", {
            "https://s.co/a": (302, "https://evil.com/"),
            "https://evil.com/": requests.ConnectionError(),
        })
        assert result.num_redirects is None
        assert result.final_url == "https://evil.com/"

    def test_middle_hop_is_kept_when_the_chain_breaks(self):
        result = self._resolve("https://s.co/a", {
            "https://s.co/a": (302, "https://evil.com/login"),
            "https://evil.com/login": (302, "https://dead.com/"),
            "https://dead.com/": requests.ConnectionError(),
        })
        assert result.num_redirects is None
        assert result.hops == ["https://s.co/a", "https://evil.com/login", "https://dead.com/"]

    def test_get_that_redirects_to_a_dead_site_is_not_reported_as_reached(self):
        def send(adapter, request, **kwargs):
            if request.url == "https://dead.com/":
                raise requests.ConnectionError(request=request)
            if request.method == "HEAD":
                return _response(request.url)
            return _response(request.url, 302, "https://dead.com/")

        with patch("services.url_utils.socket.getaddrinfo", _lookup({})), \
             patch("requests.adapters.HTTPAdapter.send", send):
            result = resolve_url("https://s.co/a")
        assert result.num_redirects is None
        assert result.hops == ["https://s.co/a", "https://dead.com/"]

    def test_redirect_to_internal_address_is_blocked(self):
        result = self._resolve(
            "https://s.co/a",
            {"https://s.co/a": (302, "http://intranet.example/")},
            {"intranet.example": "10.0.0.5"},
        )
        assert result.num_redirects is None

    def test_nothing_is_opened_when_visits_are_off(self, monkeypatch):
        monkeypatch.setattr(config, "visit_sites", False)
        with patch("services.url_utils.socket.getaddrinfo") as lookup, \
             patch("requests.adapters.HTTPAdapter.send") as send:
            result = resolve_url("https://evil.com/")
        assert result.num_redirects is None
        assert result.hops == ["https://evil.com/"]
        lookup.assert_not_called()
        send.assert_not_called()

    def test_internal_address_is_never_requested(self):
        with pytest.raises(BlockedAddressError):
            PublicOnlySession().get("http://127.0.0.1/")
