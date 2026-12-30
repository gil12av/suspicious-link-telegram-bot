"""Tests for the threat feeds."""
import io
import logging
import os
import time
import zipfile
from unittest.mock import MagicMock, patch

import pytest
import requests

from services import feeds
from services.feeds import Feed, FeedUnavailable, build_index, check_feeds, is_listed

LISTED = "https://evil.com/login"


@pytest.mark.parametrize("url, entry, expected", [
    ("https://evil.com/login", LISTED, True),
    ("http://evil.com/login", LISTED, True),
    ("https://www.evil.com/login/", LISTED, True),
    ("https://evil.com/login?user=1", LISTED, True),
    ("https://evil.com/login/step2", LISTED, True),
    ("https://evil.com/anything", "https://evil.com/", True),
    ("https://evil.com/login2", LISTED, False),
    ("https://evil.com/", LISTED, False),
    ("https://evil.com.other-site.net/", "https://evil.com", False),
    ("https://evil.com:8080/login", LISTED, False),
    ("https://host.com/view?id=2", "https://host.com/view?id=1", False),
    ("https://host.com/view?id=1", "https://host.com/view?id=1", True),
])
def test_is_listed(url, entry, expected):
    assert is_listed(url, build_index([entry])) is expected


@pytest.mark.parametrize("url, similar", [
    ("https://host.com/view?id=2", True),
    ("https://host.com/view", True),
    ("https://host.com/other?id=1", False),
])
def test_same_page_with_other_parameters_is_similar_not_listed(url, similar, monkeypatch):
    feed = MagicMock(**{"index.return_value": build_index(["https://host.com/view?id=1"])})
    feed.name = "OpenPhish"
    monkeypatch.setattr(feeds, "FEEDS", [feed])
    result = check_feeds([url])
    assert result.hits == []
    assert result.similar == (["OpenPhish"] if similar else [])


URLHAUS_CSV = (
    b'# comment\r\n'
    b'"1","2026-12-30","http://bad.com/a.exe","online","","malware","","https://urlhaus.abuse.ch/url/1/","x"\r\n'
)


def test_urlhaus_reads_plain_and_zipped_csv_without_reference_links():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("csv.txt", URLHAUS_CSV)
    assert feeds.parse_urlhaus(URLHAUS_CSV) == ["http://bad.com/a.exe"]
    assert feeds.parse_urlhaus(buffer.getvalue()) == ["http://bad.com/a.exe"]


@pytest.fixture
def feed(tmp_path, monkeypatch):
    monkeypatch.setattr(feeds.config, "feeds_dir", tmp_path)
    return Feed("Test", "test.txt", lambda: "https://feed.example/SECRETKEY/list", feeds.parse_openphish)


def _reply(content=b"", status=200):
    return MagicMock(status_code=status, content=content)


def _save(feed, age_seconds):
    feed.path.write_bytes(LISTED.encode())
    then = time.time() - age_seconds
    os.utime(feed.path, (then, then))


def test_downloads_once_and_reuses_the_copy(feed):
    with patch("services.feeds.requests.get", return_value=_reply(LISTED.encode())) as get:
        assert is_listed(LISTED, feed.index())
        assert is_listed(LISTED, feed.index())
    assert get.call_count == 1


@pytest.mark.parametrize("reply", [_reply(status=410), _reply(b"<html>moved</html>")])
def test_bad_reply_is_unavailable_and_not_saved(feed, reply):
    with patch("services.feeds.requests.get", return_value=reply):
        with pytest.raises(FeedUnavailable):
            feed.index()
    assert not feed.path.exists()


def test_failed_download_uses_a_copy_from_the_last_day(feed):
    _save(feed, 2 * 60 * 60)
    with patch("services.feeds.requests.get", side_effect=requests.ConnectionError()):
        assert is_listed(LISTED, feed.index())


def test_failed_download_rejects_an_old_copy_and_waits_before_retrying(feed):
    _save(feed, 3 * 24 * 60 * 60)
    with patch("services.feeds.requests.get", side_effect=requests.ConnectionError()) as get:
        for _ in range(2):
            with pytest.raises(FeedUnavailable):
                feed.index()
    assert get.call_count == 1


def test_auth_key_never_reaches_the_log(feed, monkeypatch, caplog):
    monkeypatch.setattr(feeds, "FEEDS", [feed])
    error = requests.ConnectionError("https://feed.example/SECRETKEY/list")
    with caplog.at_level(logging.DEBUG), patch("services.feeds.requests.get", side_effect=error):
        assert check_feeds([LISTED]).unavailable == ["Test"]
    assert "Test unavailable" in caplog.text
    assert "SECRETKEY" not in caplog.text


def test_urlhaus_without_a_key_is_unavailable(monkeypatch):
    monkeypatch.setattr(feeds.config, "urlhaus_auth_key", "")
    with pytest.raises(FeedUnavailable):
        feeds._urlhaus_url()


def test_every_hop_is_checked(monkeypatch):
    monkeypatch.setattr(feeds, "FEEDS", [
        MagicMock(**{"index.return_value": build_index([LISTED])}),
    ])
    feeds.FEEDS[0].name = "OpenPhish"
    assert check_feeds([LISTED, "https://harmless.com"]).hits == ["OpenPhish"]
    assert check_feeds(["https://harmless.com"]).hits == []
