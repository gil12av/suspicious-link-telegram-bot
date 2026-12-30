"""Tests for link analysis heuristics."""
import datetime
from unittest.mock import patch

from core.schemas import UrlResult
from services.link_checker import analyze_url, get_domain_age_days, _generate_recommendation


class WhoisRecord:
    def __init__(self, creation_date):
        self.creation_date = creation_date


def test_get_domain_age_days_retries_parent_domain():
    creation_date = datetime.datetime.now() - datetime.timedelta(days=365)

    with patch("services.link_checker._lookup_whois_record") as mock_lookup:
        mock_lookup.side_effect = [
            Exception("subdomain lookup failed"),
            WhoisRecord(creation_date),
        ]

        age_days = get_domain_age_days("www.google.co.il")

    assert age_days is not None
    assert 364 <= age_days <= 366
    assert mock_lookup.call_args_list[0].args == ("www.google.co.il",)
    assert mock_lookup.call_args_list[1].args == ("google.co.il",)


def test_generate_recommendation_for_unknown_checks_is_informational():
    result = UrlResult(
        original_url="https://example.com",
        normalized_url="https://example.com",
        domain="example.com",
        domain_age_days=None,
        ssl_valid=None,
        num_redirects=None,
        feeds_hit=[],
        recommendation="",
    )

    recommendation = _generate_recommendation(result)

    assert recommendation.startswith("ℹ️ No strong risk signals were found")
    assert "Take precautions" not in recommendation


def test_generate_recommendation_for_feed_hit_is_unsafe():
    result = UrlResult(
        original_url="https://bad.example",
        normalized_url="https://bad.example",
        domain="bad.example",
        domain_age_days=None,
        ssl_valid=None,
        num_redirects=None,
        feeds_hit=["OpenPhish"],
        recommendation="",
    )

    recommendation = _generate_recommendation(result)

    assert recommendation.startswith("🚨 UNSAFE")
    assert "OpenPhish" in recommendation


@patch("services.link_checker.check_local_feeds", return_value=[])
@patch("services.link_checker.check_ssl_valid", return_value=True)
@patch("services.link_checker.get_domain_age_days", return_value=365)
@patch("services.link_checker.count_redirects")
@patch("services.link_checker.extract_domain", return_value="example.com")
@patch("services.link_checker.expand_url", return_value=("https://example.com", 0))
@patch("services.link_checker.normalize_url", return_value="https://example.com")
def test_analyze_url_keeps_zero_redirects_from_expand(
    mock_normalize,
    mock_expand,
    mock_extract_domain,
    mock_count_redirects,
    mock_get_age,
    mock_ssl,
    mock_feeds,
):
    result = analyze_url("https://example.com")

    assert result.num_redirects == 0
    mock_count_redirects.assert_not_called()
