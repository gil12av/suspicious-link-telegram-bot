"""Smoke tests for the analysis pipeline"""
import pytest
from unittest.mock import patch, MagicMock

from core.formatters import format_message_analysis
from core.pipeline import analyze_message, _classify_with_ml
from core.schemas import MessageAnalysis, UrlResult, MlResult


class TestPipelineSmoke:
    """Smoke tests for the analysis pipeline"""

    @patch('core.pipeline.extract_urls')
    @patch('core.pipeline.analyze_url')
    @patch('core.pipeline._classify_with_ml')
    def test_pipeline_with_single_url(self, mock_classify_ml, mock_analyze_url, mock_extract_urls):
        """Test pipeline with a single URL"""
        # Setup mocks
        mock_extract_urls.return_value = ["https://example.com"]

        mock_url_result = MagicMock()
        mock_url_result.original_url = "https://example.com"
        mock_url_result.normalized_url = "https://example.com"
        mock_url_result.domain = "example.com"
        mock_url_result.domain_age_days = 365
        mock_url_result.ssl_valid = True
        mock_url_result.num_redirects = 1
        mock_url_result.feeds_hit = []
        mock_url_result.recommendation = "✅ The link looking good according to existing tests."

        mock_analyze_url.return_value = mock_url_result

        mock_ml_result = MlResult(
            label="legit",
            confidence=0.95,
            proba_vector=[0.05, 0.95],
            reasons=[]
        )
        mock_classify_ml.return_value = mock_ml_result

        # Run pipeline
        result = analyze_message("Check this link: https://example.com")

        # Verify structure
        assert isinstance(result, MessageAnalysis)
        assert result.original_text == "Check this link: https://example.com"
        assert result.extracted_urls == ["https://example.com"]
        assert len(result.results) == 1

        analysis_result = result.results[0]
        assert analysis_result.url_result == mock_url_result
        assert analysis_result.ml_result.label == "legit"
        assert analysis_result.ml_result.confidence == 0.95

    @patch('core.pipeline.extract_urls')
    def test_pipeline_no_urls(self, mock_extract_urls):
        """Test pipeline with no URLs found"""
        mock_extract_urls.return_value = []

        result = analyze_message("This is just plain text")

        assert isinstance(result, MessageAnalysis)
        assert result.extracted_urls == []
        assert result.results == []

    @patch('core.pipeline.extract_urls')
    @patch('core.pipeline.analyze_url')
    def test_pipeline_url_analysis_fails(self, mock_analyze_url, mock_extract_urls):
        """Test pipeline when URL analysis fails"""
        mock_extract_urls.return_value = ["https://badurl.com"]
        mock_analyze_url.side_effect = Exception("Analysis failed")

        result = analyze_message("Check https://badurl.com")

        assert isinstance(result, MessageAnalysis)
        assert len(result.results) == 1

        # Should have error result
        analysis_result = result.results[0]
        assert "Error analyzing link" in analysis_result.url_result.recommendation
        assert analysis_result.ml_result.label == "unknown"

    @patch('core.pipeline.extract_urls')
    @patch('core.pipeline.analyze_url')
    @patch('core.pipeline.ml_predict')
    def test_pipeline_ml_fails(self, mock_ml_predict, mock_analyze_url, mock_extract_urls):
        """Test pipeline when ML classification fails"""
        mock_extract_urls.return_value = ["https://example.com"]

        mock_url_result = MagicMock()
        mock_url_result.original_url = "https://example.com"
        mock_url_result.recommendation = "Some recommendation"

        mock_analyze_url.return_value = mock_url_result
        mock_ml_predict.side_effect = Exception("ML failed")

        result = analyze_message("Check https://example.com")

        assert isinstance(result, MessageAnalysis)
        assert len(result.results) == 1

        analysis_result = result.results[0]
        assert analysis_result.ml_result.label == "unknown"
        assert "ML classification failed" in analysis_result.ml_result.reasons


@patch('core.pipeline.ml_predict', side_effect=Exception("secret-path"))
@patch('core.pipeline.analyze_url', side_effect=Exception("https://a.com/secret-path"))
def test_message_content_is_not_logged(mock_analyze_url, mock_ml, caplog):
    result = analyze_message("private words https://a.com/secret-path", ["https://b.com"])
    assert result.extracted_urls == ["https://a.com/secret-path", "https://b.com"]
    assert "Link analysis failed" in caplog.text
    assert "secret-path" not in caplog.text
    assert "private words" not in caplog.text


@pytest.mark.parametrize("url", ["https://evil..com/login", "https://evil.com:99999/x"])
def test_malformed_link_does_not_claim_the_lists_were_checked(url):
    message = format_message_analysis(analyze_message(url))[0]
    assert "Could not fully check" in message
    assert "Not listed" not in message
    assert "not checked: OpenPhish, URLhaus" in message
