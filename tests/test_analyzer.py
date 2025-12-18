"""Tests for the sentiment analyzer."""

import pytest
from unittest.mock import Mock, patch


class TestSentimentAnalyzer:
    """Tests for SentimentAnalyzer class."""

    @pytest.fixture
    def mock_settings(self):
        """Create mock settings."""
        settings = Mock()
        settings.keyneg_engine = "python"
        settings.keyneg_model_path = None
        settings.industries_list = []
        settings.keyneg_extend_default = True
        settings.alert_negativity_threshold = 0.6
        settings.alert_departure_enabled = True
        settings.alert_escalation_enabled = True
        return settings

    def test_analyze_negative_text(self, mock_settings):
        """Test analyzing negative text."""
        with patch("keyneg_slack.analyzer.get_settings", return_value=mock_settings):
            from keyneg_slack.analyzer import SentimentAnalyzer

            # Mock the KeyNeg import
            with patch("keyneg_slack.analyzer.SentimentAnalyzer._init_python_engine") as mock_init:
                mock_keyneg = Mock()
                mock_keyneg.analyze.return_value = {
                    "negativity_score": 0.75,
                    "top_sentiment": "frustration",
                    "sentiments": [("frustration", 0.75), ("anger", 0.6)],
                    "keywords": [("terrible", 0.8), ("awful", 0.7)],
                    "categories": ["workplace"],
                }
                mock_init.return_value = mock_keyneg

                analyzer = SentimentAnalyzer(mock_settings)
                result = analyzer.analyze("This is terrible and awful")

                assert result.negativity_score == 0.75
                assert result.top_sentiment == "frustration"
                assert len(result.keywords) == 2

    def test_should_alert_high_negativity(self, mock_settings):
        """Test alert triggering on high negativity."""
        with patch("keyneg_slack.analyzer.get_settings", return_value=mock_settings):
            from keyneg_slack.analyzer import SentimentAnalyzer, SentimentResult

            analyzer = SentimentAnalyzer(mock_settings)

            # High negativity result
            result = SentimentResult(
                text_length=50,
                word_count=10,
                negativity_score=0.8,
                top_sentiment="frustration",
                sentiments=[],
                keywords=[],
                categories=[],
            )

            should_alert, reasons = analyzer.should_alert(result)
            assert should_alert is True
            assert any("High negativity" in r for r in reasons)

    def test_should_alert_departure_intent(self, mock_settings):
        """Test alert triggering on departure intent."""
        with patch("keyneg_slack.analyzer.get_settings", return_value=mock_settings):
            from keyneg_slack.analyzer import SentimentAnalyzer, SentimentResult

            analyzer = SentimentAnalyzer(mock_settings)

            # Departure intent result
            result = SentimentResult(
                text_length=50,
                word_count=10,
                negativity_score=0.4,
                top_sentiment="career uncertainty",
                sentiments=[],
                keywords=[],
                categories=[],
                departure_intent=True,
                departure_confidence=0.8,
                departure_signals=["updating resume"],
            )

            should_alert, reasons = analyzer.should_alert(result)
            assert should_alert is True
            assert any("Departure intent" in r for r in reasons)

    def test_no_alert_low_negativity(self, mock_settings):
        """Test no alert on low negativity."""
        with patch("keyneg_slack.analyzer.get_settings", return_value=mock_settings):
            from keyneg_slack.analyzer import SentimentAnalyzer, SentimentResult

            analyzer = SentimentAnalyzer(mock_settings)

            # Low negativity result
            result = SentimentResult(
                text_length=50,
                word_count=10,
                negativity_score=0.2,
                top_sentiment=None,
                sentiments=[],
                keywords=[],
                categories=[],
            )

            should_alert, reasons = analyzer.should_alert(result)
            assert should_alert is False
            assert len(reasons) == 0


class TestChannelSummary:
    """Tests for channel summary functionality."""

    @pytest.fixture
    def mock_settings(self):
        """Create mock settings."""
        settings = Mock()
        settings.keyneg_engine = "python"
        settings.keyneg_model_path = None
        settings.industries_list = []
        settings.keyneg_extend_default = True
        settings.alert_negativity_threshold = 0.6
        settings.alert_departure_enabled = True
        settings.alert_escalation_enabled = True
        return settings

    def test_empty_messages(self, mock_settings):
        """Test summary with no messages."""
        with patch("keyneg_slack.analyzer.get_settings", return_value=mock_settings):
            from keyneg_slack.analyzer import SentimentAnalyzer

            analyzer = SentimentAnalyzer(mock_settings)
            summary = analyzer.get_channel_summary([])

            assert summary["message_count"] == 0
            assert summary["avg_negativity"] == 0.0
