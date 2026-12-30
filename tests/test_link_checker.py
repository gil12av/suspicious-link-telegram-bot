"""Tests for link analysis and the final verdict."""
import datetime
from unittest.mock import patch

import pytest

from core.schemas import UrlResult, Verdict
from core.verdict import decide
from services.feeds import FeedCheck
from services.link_checker import analyze_url, get_domain_age_days
from services.url_utils import Resolution


class WhoisRecord:
    def __init__(self, creation_date):
        self.creation_date = creation_date


def test_domain_age_uses_the_registered_domain():
    created = datetime.datetime.now() - datetime.timedelta(days=365)
    with patch("services.link_checker._lookup_whois_record", return_value=WhoisRecord(created)) as lookup:
        assert get_domain_age_days("www.google.co.il") == 365
    lookup.assert_called_once_with("google.co.il")


@pytest.mark.parametrize("host", ["185.22.1.9", "someone.github.io"])
def test_domain_age_is_unknown_when_it_would_mislead(host):
    with patch("services.link_checker._lookup_whois_record") as lookup:
        assert get_domain_age_days(host) is None
    lookup.assert_not_called()


def _result(**overrides):
    values = dict(
        original_url="https://example.com", normalized_url="https://example.com",
        domain="example.com", domain_age_days=900, ssl_valid=True, num_redirects=0,
        feeds_hit=[], recommendation="", feeds_unavailable=[],
    )
    return UrlResult(**{**values, **overrides})


@pytest.mark.parametrize("overrides, verdict", [
    ({}, Verdict.NO_FINDINGS),
    ({"feeds_hit": ["OpenPhish"], "domain_age_days": None}, Verdict.DANGEROUS),
    ({"domain_age_days": 2}, Verdict.SUSPICIOUS),
    ({"ssl_valid": False, "num_redirects": None}, Verdict.SUSPICIOUS),
    ({"num_redirects": 3}, Verdict.SUSPICIOUS),
    ({"domain": "185.22.1.9"}, Verdict.SUSPICIOUS),
    ({"normalized_url": "http://185.22.1.9/a"}, Verdict.SUSPICIOUS),
    ({"normalized_url": "https://paypal.com@evil.com"}, Verdict.SUSPICIOUS),
    ({"feeds_similar": ["OpenPhish"]}, Verdict.SUSPICIOUS),
    ({"num_redirects": None}, Verdict.INCOMPLETE),
    ({"feeds_unavailable": ["OpenPhish"]}, Verdict.INCOMPLETE),
    ({"feeds_unavailable": ["URLhaus"]}, Verdict.NO_FINDINGS),
])
def test_verdict(overrides, verdict):
    assert decide(_result(**overrides))[0] is verdict


def test_missing_checks_are_named():
    _, text = decide(_result(feeds_unavailable=["URLhaus"], domain_age_days=None))
    assert "Not checked: URLhaus threat list, domain age." in text


def test_analyze_url_checks_the_original_and_the_final_link():
    hops = ["https://s.co/a", "https://evil.com:8443/x"]
    with patch("services.link_checker.resolve_url", return_value=Resolution(hops[1], 1, hops)), \
         patch("services.link_checker.check_feeds", return_value=FeedCheck(hits=["OpenPhish"], unavailable=["URLhaus"])) as check, \
         patch("services.link_checker.get_domain_age_days", return_value=365), \
         patch("services.link_checker.check_ssl_valid", return_value=True) as ssl:
        result = analyze_url("s.co/a")
    check.assert_called_once_with(hops)
    ssl.assert_called_once_with("evil.com:8443")
    assert result.domain == "evil.com"
    assert result.num_redirects == 1
    assert result.feeds_unavailable == ["URLhaus"]
    assert result.verdict is Verdict.DANGEROUS
