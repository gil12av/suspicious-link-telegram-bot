"""Tests for link analysis and the final verdict."""
import datetime
from unittest.mock import patch

import pytest

from core.schemas import UrlResult, Verdict
from core.verdict import decide, missing_checks
from services.feeds import FeedCheck
from services.site_identity import SiteIdentity
from services.link_checker import analyze_url, get_domain_age_days
from services.url_utils import Resolution


class WhoisRecord:
    def __init__(self, creation_date):
        self.creation_date = creation_date


def test_domain_age_uses_the_registered_domain():
    created = datetime.datetime.now() - datetime.timedelta(days=365)
    with patch("services.link_checker._lookup_whois_record", return_value=WhoisRecord(created)) as lookup:
        assert get_domain_age_days("www.google.co.uk") == 365
    lookup.assert_called_once_with("google.co.uk")


@pytest.mark.parametrize("text, known", [
    ("domain: leumi.co.il\nassigned:     18-01-1996\nvalidity:     N/A\n", True),
    ("% No data was found to match the request criteria.", False),
])
def test_israeli_domain_age_comes_from_the_assigned_date(text, known):
    with patch("services.link_checker.NICClient.whois_lookup", return_value=text) as lookup:
        age = get_domain_age_days("www.leumi.co.il")
    assert lookup.call_args.args[1] == "leumi.co.il"
    assert (age is not None and age > 10_000) is known


@pytest.mark.parametrize("host", ["185.22.1.9", "someone.github.io", "someone.weebly.com"])
def test_domain_age_is_unknown_when_it_would_mislead(host):
    with patch("services.link_checker._lookup_whois_record") as lookup:
        assert get_domain_age_days(host) is None
    lookup.assert_not_called()


def _result(**overrides):
    values = dict(
        original_url="https://example.com", normalized_url="https://example.com",
        domain="example.com", domain_age_days=900, ssl_valid=True, num_redirects=0,
        feeds_hit=[], feeds_unavailable=[],
    )
    return UrlResult(**{**values, **overrides})


@pytest.mark.parametrize("overrides, verdict", [
    ({}, Verdict.NO_FINDINGS),
    ({"feeds_hit": ["OpenPhish"], "domain_age_days": None}, Verdict.DANGEROUS),
    ({"domain_age_days": 2}, Verdict.SUSPICIOUS),
    ({"ssl_valid": False, "num_redirects": None}, Verdict.SUSPICIOUS),
    ({"num_redirects": 3}, Verdict.NO_FINDINGS),  # one weak sign is common on real sites
    ({"num_redirects": 3, "domain_age_days": 90}, Verdict.SUSPICIOUS),
    ({"identity": SiteIdentity(official_name="X")}, Verdict.OFFICIAL),
    ({"identity": SiteIdentity(official_name="X"), "feeds_hit": ["OpenPhish"]}, Verdict.DANGEROUS),
    ({"identity": SiteIdentity(official_name="X"), "ssl_valid": False}, Verdict.SUSPICIOUS),
    ({"identity": SiteIdentity(official_name="X"), "num_redirects": None}, Verdict.OFFICIAL),
    ({"identity": SiteIdentity(official_name="X"), "feeds_unavailable": ["OpenPhish"]}, Verdict.INCOMPLETE),
    ({"identity": SiteIdentity(official_name="X"), "num_redirects": None,
      "normalized_url": "https://x.com/go?id=7"}, Verdict.INCOMPLETE),
    ({"identity": SiteIdentity(official_name="X"), "normalized_url": "https://x.com/go?id=7"}, Verdict.OFFICIAL),
    ({"identity": SiteIdentity(official_name="X"),
      "normalized_url": "https://x.com/go?to=https%3A%2F%2Fevil.xyz"}, Verdict.INCOMPLETE),
    ({"identity": SiteIdentity(official_name="X"),
      "normalized_url": "https://x.com/go?to=%252F%252Fevil.xyz"}, Verdict.INCOMPLETE),
    ({"identity": SiteIdentity(imitates="X", disguised=True), "domain_age_days": 4000}, Verdict.SUSPICIOUS),
    ({"normalized_url": "https://leumi.co.il%2eevil.com/"}, Verdict.SUSPICIOUS),
    ({"identity": SiteIdentity(imitates="X")}, Verdict.SUSPICIOUS),
    ({"identity": SiteIdentity(imitates="X"), "domain_age_days": None}, Verdict.SUSPICIOUS),
    ({"identity": SiteIdentity(imitates="X"), "domain_age_days": 4000}, Verdict.NO_FINDINGS),
    ({"identity": SiteIdentity(shared_host="pages.dev")}, Verdict.NO_FINDINGS),
    ({"identity": SiteIdentity(shared_host="pages.dev", random_name=True)}, Verdict.SUSPICIOUS),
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
    result = _result(feeds_unavailable=["URLhaus"], domain_age_days=None)
    assert missing_checks(result) == ["גיל האתר", "רשימת URLhaus"]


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
