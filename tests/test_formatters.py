"""Tests for core/formatters.py — message formatting logic."""
import pytest
from core.formatters import format_analysis_result, format_message_analysis
from core.schemas import AnalysisResult, MessageAnalysis, MlResult, UrlResult


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _log(scenario: str, expected: str, got, passed: bool = True):
    status = "PASS" if passed else "FAIL"
    print(f"\n  Scenario : {scenario}")
    print(f"  Expected : {expected}")
    print(f"  Got      : {got!r}")
    print(f"  Status   : {status}")


def _make_url_result(**overrides) -> UrlResult:
    defaults = dict(
        original_url="https://example.com",
        normalized_url="https://example.com",
        domain="example.com",
        domain_age_days=365,
        ssl_valid=True,
        num_redirects=1,
        feeds_hit=[],
        recommendation="Looks fine.",
    )
    return UrlResult(**{**defaults, **overrides})


def _make_ml_result(**overrides) -> MlResult:
    defaults = dict(label="legit", confidence=0.95, proba_vector=[0.05, 0.95], reasons=[])
    return MlResult(**{**defaults, **overrides})


def _make_analysis(url_result=None, ml_result=None) -> AnalysisResult:
    return AnalysisResult(
        url_result=url_result or _make_url_result(),
        ml_result=ml_result or _make_ml_result(),
    )


# ---------------------------------------------------------------------------
# format_message_analysis
# ---------------------------------------------------------------------------

class TestFormatMessageAnalysis:
    def test_no_urls_returns_none_sentinel(self):
        analysis = MessageAnalysis(original_text="hello", extracted_urls=[], results=[])
        result = format_message_analysis(analysis)
        _log(
            scenario="Message with no URL",
            expected="[None]  (sentinel so the bot shows a friendly prompt)",
            got=result,
        )
        assert result == [None]

    def test_single_url_returns_one_message(self):
        analysis = MessageAnalysis(
            original_text="https://example.com",
            extracted_urls=["https://example.com"],
            results=[_make_analysis()],
        )
        messages = format_message_analysis(analysis)
        _log(
            scenario="Message with one URL",
            expected="list of 1 message string containing 'example.com'",
            got=f"{len(messages)} message(s), first 80 chars: {messages[0][:80]!r}",
        )
        assert len(messages) == 1
        assert isinstance(messages[0], str)
        assert "example.com" in messages[0]

    def test_multiple_urls_return_one_message_each(self):
        results = [
            _make_analysis(_make_url_result(original_url="https://a.com", domain="a.com")),
            _make_analysis(_make_url_result(original_url="https://b.com", domain="b.com")),
        ]
        analysis = MessageAnalysis(
            original_text="https://a.com https://b.com",
            extracted_urls=["https://a.com", "https://b.com"],
            results=results,
        )
        messages = format_message_analysis(analysis)
        _log(
            scenario="Message with two URLs",
            expected="2 messages, first contains 'a.com', second contains 'b.com'",
            got=f"{len(messages)} message(s): {[m[:50] for m in messages]}",
        )
        assert len(messages) == 2
        assert "a.com" in messages[0]
        assert "b.com" in messages[1]


# ---------------------------------------------------------------------------
# format_analysis_result — safe link
# ---------------------------------------------------------------------------

class TestFormatAnalysisResultSafe:
    def setup_method(self):
        self.result = _make_analysis()
        self.text = format_analysis_result(self.result)

    def test_contains_url(self):
        expected = "https://example.com"
        _log("Safe link — URL present", f"text contains {expected!r}", expected in self.text)
        assert expected in self.text

    def test_contains_domain(self):
        expected = "example.com"
        _log("Safe link — domain present", f"text contains {expected!r}", expected in self.text)
        assert expected in self.text

    def test_ssl_valid_shown(self):
        _log("Safe link — SSL status", "text contains 'Valid'", "Valid" in self.text)
        assert "Valid" in self.text

    def test_domain_age_shown(self):
        _log("Safe link — domain age", "text contains '365'", "365" in self.text)
        assert "365" in self.text

    def test_redirects_shown(self):
        _log("Safe link — redirect count", "text contains '1'", "1" in self.text)
        assert "1" in self.text

    def test_no_warning_banner(self):
        _log("Safe link — no warning", "text does NOT contain 'WARNING'", "WARNING" not in self.text)
        assert "WARNING" not in self.text

    def test_feeds_not_listed(self):
        _log("Safe link — threat feeds", "text contains 'Not listed'", "Not listed" in self.text)
        assert "Not listed" in self.text

    def test_ml_label_shown(self):
        _log("Safe link — ML label", "text contains 'legit'", "legit" in self.text)
        assert "legit" in self.text

    def test_recommendation_shown(self):
        _log("Safe link — recommendation", "text contains 'Looks fine.'", "Looks fine." in self.text)
        assert "Looks fine." in self.text


# ---------------------------------------------------------------------------
# format_analysis_result — threat feed hit
# ---------------------------------------------------------------------------

class TestFormatAnalysisResultThreatFeed:
    def setup_method(self):
        url_result = _make_url_result(feeds_hit=["OpenPhish"])
        self.result = _make_analysis(url_result=url_result)
        self.text = format_analysis_result(self.result)

    def test_warning_banner_present(self):
        _log("Threat feed hit — banner", "text contains 'WARNING'", "WARNING" in self.text)
        assert "WARNING" in self.text

    def test_threat_feed_name_shown(self):
        _log("Threat feed hit — feed name", "text contains 'OpenPhish'", "OpenPhish" in self.text)
        assert "OpenPhish" in self.text

    def test_unsafe_label_shown(self):
        _log("Threat feed hit — UNSAFE label", "text contains 'UNSAFE'", "UNSAFE" in self.text)
        assert "UNSAFE" in self.text


# ---------------------------------------------------------------------------
# format_analysis_result — ML contradiction (feed hit + ML says legit)
# ---------------------------------------------------------------------------

class TestFormatAnalysisResultMlContradiction:
    def setup_method(self):
        url_result = _make_url_result(feeds_hit=["URLhaus"])
        ml_result = _make_ml_result(label="legit", confidence=0.80)
        self.result = _make_analysis(url_result=url_result, ml_result=ml_result)
        self.text = format_analysis_result(self.result)

    def test_contradiction_note_present(self):
        has_note = "contradict" in self.text.lower()
        _log(
            "ML contradiction — note shown",
            "text contains 'contradict' (feed says unsafe, ML says legit)",
            has_note,
        )
        assert has_note

    def test_still_shows_warning_banner(self):
        _log("ML contradiction — warning still shown", "text contains 'WARNING'", "WARNING" in self.text)
        assert "WARNING" in self.text


# ---------------------------------------------------------------------------
# format_analysis_result — unknown / None values
# ---------------------------------------------------------------------------

class TestFormatAnalysisResultUnknownValues:
    def setup_method(self):
        url_result = _make_url_result(domain_age_days=None, ssl_valid=None, num_redirects=None)
        self.result = _make_analysis(url_result=url_result)
        self.text = format_analysis_result(self.result)

    def test_unknown_shown_for_age(self):
        count = self.text.count("Unknown")
        _log("None values — domain age", "text contains 'Unknown' for age", f"{count} occurrence(s)")
        assert "Unknown" in self.text

    def test_unknown_shown_for_ssl(self):
        _log("None values — SSL", "text contains 'Unknown' for SSL", "Unknown" in self.text)
        assert "Unknown" in self.text

    def test_unknown_shown_for_redirects(self):
        _log("None values — redirects", "text contains 'Unknown' for redirects", "Unknown" in self.text)
        assert "Unknown" in self.text


# ---------------------------------------------------------------------------
# format_analysis_result — SSL invalid
# ---------------------------------------------------------------------------

class TestFormatAnalysisResultSslInvalid:
    def test_ssl_invalid_shown(self):
        url_result = _make_url_result(ssl_valid=False)
        text = format_analysis_result(_make_analysis(url_result=url_result))
        _log("SSL invalid", "text contains 'Invalid'", "Invalid" in text)
        assert "Invalid" in text


# ---------------------------------------------------------------------------
# format_analysis_result — ML confidence display
# ---------------------------------------------------------------------------

class TestFormatAnalysisResultMlConfidence:
    def test_confidence_rounded_shown(self):
        ml_result = _make_ml_result(label="phishing", confidence=0.88)
        text = format_analysis_result(_make_analysis(ml_result=ml_result))
        _log("ML confidence — value shown", "text contains '0.88'", "0.88" in text)
        assert "0.88" in text

    def test_no_confidence_when_none(self):
        ml_result = _make_ml_result(label="unknown", confidence=None)
        text = format_analysis_result(_make_analysis(ml_result=ml_result))
        _log("ML confidence — None", "no crash, text contains label 'unknown'", "unknown" in text)
        assert "unknown" in text
