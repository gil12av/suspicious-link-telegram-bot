"""Tests for URL utilities"""
import pytest
from services.url_utils import extract_urls, normalize_url, is_url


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
