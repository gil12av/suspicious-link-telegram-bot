"""Tests for the reply about a link."""
import re

import pytest

from core.formatters import ADVICE, HEADLINES, format_analysis_result, format_message_analysis
from core.schemas import AnalysisResult, MessageAnalysis, MlResult, UrlResult, Verdict
from services.site_identity import SiteIdentity


def _analysis(**overrides) -> AnalysisResult:
    values = dict(
        original_url="https://example.com/login", normalized_url="https://example.com/login",
        domain="example.com", domain_age_days=4000, ssl_valid=True, num_redirects=0,
        feeds_hit=[], verdict=Verdict.NO_FINDINGS,
    )
    ml = MlResult(label="legit", confidence=0.95, proba_vector=None, reasons=[])
    return AnalysisResult(UrlResult(**{**values, **overrides}), ml)


def _text(**overrides) -> str:
    return format_analysis_result(_analysis(**overrides))


@pytest.mark.parametrize("verdict", list(Verdict))
def test_reply_starts_with_the_verdict_and_gives_advice(verdict):
    text = _text(verdict=verdict, identity=SiteIdentity(official_name="בנק לאומי"))
    assert text.startswith(HEADLINES[verdict].format(name="בנק לאומי"))
    assert ADVICE[verdict] in text


def test_reasons_come_before_technical_details():
    text = _text(verdict=Verdict.SUSPICIOUS, reasons=["סיבה אחת", "סיבה שנייה"])
    assert text.index("• סיבה אחת") < text.index("• סיבה שנייה") < text.index("<blockquote expandable>")


def test_no_reasons_section_when_nothing_was_found():
    assert "למה?" not in _text()


def test_link_is_never_clickable():
    text = _text(original_url="https://evil.com/a", verdict=Verdict.DANGEROUS)
    assert "<code>evil.com/a</code>" in text
    assert "http" not in text


def test_outside_text_is_escaped():
    text = _text(original_url="https://evil.com/?a=<b>&c", reasons=["<i>x"], verdict=Verdict.SUSPICIOUS)
    assert "evil.com/?a=&lt;b&gt;&amp;c" in text
    assert "&lt;i&gt;x" in text


def test_long_link_is_cut_without_breaking_html():
    text = _text(original_url="https://evil.com/" + "&" * 5000)
    assert len(text) < 1500
    assert "…</code>" in text
    assert not re.search(r"&(?!amp;|lt;|gt;|quot;|#x27;)", text)


@pytest.mark.parametrize("domain, shown", [
    ("evil.com", True), ("www.example.com", False), ("example.com", False), ("", False),
])
def test_destination_is_shown_only_when_it_is_another_site(domain, shown):
    assert ("מוביל אל" in _text(domain=domain)) is shown


def test_missing_checks_are_named():
    text = _text(domain_age_days=None, feeds_unavailable=["URLhaus"])
    assert "מה לא הצלחתי לבדוק: גיל האתר, רשימת URLhaus." in text


def test_unchecked_feeds_are_not_reported_as_clean():
    text = _text(feeds_unavailable=["OpenPhish", "URLhaus"], verdict=Verdict.INCOMPLETE)
    assert "רשימות הונאה: לא נבדקו" in text


def test_ml_guess_is_not_shown():
    assert "legit" not in _text() and "0.95" not in _text()


def test_one_reply_per_link():
    assert format_message_analysis(MessageAnalysis("hi", [], [])) == []
    two = MessageAnalysis("x", ["a", "b"], [_analysis(original_url="a.com"), _analysis(original_url="b.com")])
    replies = format_message_analysis(two)
    assert ["a.com" in replies[0], "b.com" in replies[1]] == [True, True]
