"""Tests for feed services"""
import pytest
import tempfile
import os
from pathlib import Path
from unittest.mock import patch, mock_open

from services.feeds import check_in_openphish, check_in_urlhaus, check_local_feeds


class TestCheckInOpenphish:
    """Test OpenPhish feed checking"""

    @patch('services.feeds.refresh_openphish')
    def test_check_in_openphish_found(self, mock_refresh):
        """Test when URL is found in OpenPhish feed"""
        mock_refresh.return_value = "/fake/path"
        mock_file_content = "https://malicious.com\nhttps://example.com\n"

        with patch('builtins.open', mock_open(read_data=mock_file_content)):
            result = check_in_openphish("https://example.com")
            assert result is True

    @patch('services.feeds.refresh_openphish')
    def test_check_in_openphish_not_found(self, mock_refresh):
        """Test when URL is not found in OpenPhish feed"""
        mock_refresh.return_value = "/fake/path"
        mock_file_content = "https://malicious.com\nhttps://other.com\n"

        with patch('builtins.open', mock_open(read_data=mock_file_content)):
            result = check_in_openphish("https://example.com")
            assert result is False

    @patch('services.feeds.refresh_openphish')
    def test_check_in_openphish_partial_match(self, mock_refresh):
        """Test partial URL matching (common in phishing feeds)"""
        mock_refresh.return_value = "/fake/path"
        mock_file_content = "https://example.com/login\n"

        with patch('builtins.open', mock_open(read_data=mock_file_content)):
            result = check_in_openphish("https://example.com/login?user=test")
            assert result is True


class TestCheckInUrlhaus:
    """Test URLhaus feed checking"""

    @patch('services.feeds.refresh_urlhaus')
    def test_check_in_urlhaus_found(self, mock_refresh):
        """Test when URL is found in URLhaus feed"""
        mock_refresh.return_value = "/fake/path"
        mock_file_content = 'id,date,url,status\n1,2024-01-01,https://malicious.com,online\n2,2024-01-01,https://example.com,online\n'

        with patch('builtins.open', mock_open(read_data=mock_file_content)):
            result = check_in_urlhaus("https://example.com")
            assert result is True

    @patch('services.feeds.refresh_urlhaus')
    def test_check_in_urlhaus_not_found(self, mock_refresh):
        """Test when URL is not found in URLhaus feed"""
        mock_refresh.return_value = "/fake/path"
        mock_file_content = 'id,date,url,status\n1,2024-01-01,https://malicious.com,online\n'

        with patch('builtins.open', mock_open(read_data=mock_file_content)):
            result = check_in_urlhaus("https://example.com")
            assert result is False


class TestCheckLocalFeeds:
    """Test combined feed checking"""

    @patch('services.feeds.check_in_openphish')
    @patch('services.feeds.check_in_urlhaus')
    def test_both_feeds_hit(self, mock_urlhaus, mock_openphish):
        """Test when URL is found in both feeds"""
        mock_openphish.return_value = True
        mock_urlhaus.return_value = True

        result = check_local_feeds("https://malicious.com")
        assert result == ["OpenPhish", "URLhaus"]

    @patch('services.feeds.check_in_openphish')
    @patch('services.feeds.check_in_urlhaus')
    def test_single_feed_hit(self, mock_urlhaus, mock_openphish):
        """Test when URL is found in one feed"""
        mock_openphish.return_value = True
        mock_urlhaus.return_value = False

        result = check_local_feeds("https://malicious.com")
        assert result == ["OpenPhish"]

    @patch('services.feeds.check_in_openphish')
    @patch('services.feeds.check_in_urlhaus')
    def test_no_feed_hit(self, mock_urlhaus, mock_openphish):
        """Test when URL is not found in any feed"""
        mock_openphish.return_value = False
        mock_urlhaus.return_value = False

        result = check_local_feeds("https://safe.com")
        assert result == []

    @patch('services.feeds.check_in_openphish')
    @patch('services.feeds.check_in_urlhaus')
    def test_openphish_exception_handled(self, mock_urlhaus, mock_openphish):
        """Test that OpenPhish exceptions are handled gracefully"""
        mock_openphish.side_effect = Exception("Network error")
        mock_urlhaus.return_value = True

        result = check_local_feeds("https://example.com")
        assert result == ["URLhaus"]
