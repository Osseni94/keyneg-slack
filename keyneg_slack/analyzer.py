"""
KeyNeg sentiment analyzer wrapper for Slack integration.
"""

from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass
import logging

from .config import Settings, get_settings

logger = logging.getLogger(__name__)


@dataclass
class SentimentResult:
    """Result of sentiment analysis."""
    text_length: int
    word_count: int
    negativity_score: float
    top_sentiment: Optional[str]
    sentiments: List[Tuple[str, float]]
    keywords: List[Tuple[str, float]]
    categories: List[str]

    # Detection flags
    departure_intent: bool = False
    departure_confidence: float = 0.0
    departure_signals: List[str] = None

    escalation_risk: bool = False
    escalation_level: str = "low"
    escalation_signals: List[str] = None

    intensity_level: int = 0
    intensity_label: str = "neutral"

    def __post_init__(self):
        if self.departure_signals is None:
            self.departure_signals = []
        if self.escalation_signals is None:
            self.escalation_signals = []

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "text_length": self.text_length,
            "word_count": self.word_count,
            "negativity_score": self.negativity_score,
            "top_sentiment": self.top_sentiment,
            "sentiments": [{"label": s[0], "score": s[1]} for s in self.sentiments],
            "keywords": [{"keyword": k[0], "score": k[1]} for k in self.keywords],
            "categories": self.categories,
            "departure_intent": {
                "detected": self.departure_intent,
                "confidence": self.departure_confidence,
                "signals": self.departure_signals,
            },
            "escalation_risk": {
                "detected": self.escalation_risk,
                "level": self.escalation_level,
                "signals": self.escalation_signals,
            },
            "intensity": {
                "level": self.intensity_level,
                "label": self.intensity_label,
            },
        }


class SentimentAnalyzer:
    """
    Wrapper around KeyNeg for Slack integration.

    Supports both Python (keyneg) and Rust (keyneg-rs) backends.
    """

    def __init__(self, settings: Optional[Settings] = None):
        """
        Initialize the sentiment analyzer.

        Args:
            settings: Configuration settings. Uses global settings if not provided.
        """
        self.settings = settings or get_settings()
        self._keyneg = None
        self._engine = self.settings.keyneg_engine

    def _get_keyneg(self):
        """Lazy-load KeyNeg instance."""
        if self._keyneg is not None:
            return self._keyneg

        if self._engine == "rust":
            self._keyneg = self._init_rust_engine()
        else:
            self._keyneg = self._init_python_engine()

        return self._keyneg

    def _init_python_engine(self):
        """Initialize Python KeyNeg engine."""
        try:
            # Try Enterprise first
            from keyneg_enterprise import KeyNeg
            logger.info("Using KeyNeg Enterprise (Python)")
        except ImportError:
            # Fall back to open source
            from keyneg import KeyNeg
            logger.info("Using KeyNeg Open Source (Python)")

        kwargs = {"skip_license_check": True}

        if self.settings.industries_list:
            kwargs["industry"] = self.settings.industries_list
            kwargs["extend_default"] = self.settings.keyneg_extend_default

        return KeyNeg(**kwargs)

    def _init_rust_engine(self):
        """Initialize Rust KeyNeg engine."""
        try:
            from keyneg import KeyNeg
            logger.info("Using KeyNeg-RS (Rust)")

            model_path = self.settings.keyneg_model_path
            if not model_path:
                raise ValueError("KEYNEG_MODEL_PATH required for Rust engine")

            return KeyNeg(
                model_path=f"{model_path}/model.onnx",
                tokenizer_path=f"{model_path}/tokenizer.json",
            )
        except ImportError:
            logger.warning("keyneg-rs not installed, falling back to Python")
            self._engine = "python"
            return self._init_python_engine()

    def analyze(self, text: str) -> SentimentResult:
        """
        Analyze sentiment of a single text.

        Args:
            text: Text to analyze

        Returns:
            SentimentResult with full analysis
        """
        kn = self._get_keyneg()

        # Basic analysis
        result = kn.analyze(text)

        # Detection methods (if available - Enterprise only)
        departure = {"detected": False, "confidence": 0.0, "signals": []}
        escalation = {"detected": False, "risk_level": "low", "signals": []}
        intensity = {"level": 0, "label": "neutral"}

        if hasattr(kn, "detect_departure_intent"):
            departure = kn.detect_departure_intent(text)
        if hasattr(kn, "detect_escalation_risk"):
            escalation = kn.detect_escalation_risk(text)
        if hasattr(kn, "get_intensity"):
            intensity = kn.get_intensity(text)

        return SentimentResult(
            text_length=len(text),
            word_count=len(text.split()),
            negativity_score=result.get("negativity_score", 0.0),
            top_sentiment=result.get("top_sentiment"),
            sentiments=result.get("sentiments", []),
            keywords=result.get("keywords", []),
            categories=result.get("categories", []),
            departure_intent=departure.get("detected", False),
            departure_confidence=departure.get("confidence", 0.0),
            departure_signals=departure.get("signals", []),
            escalation_risk=escalation.get("detected", False),
            escalation_level=escalation.get("risk_level", "low"),
            escalation_signals=escalation.get("signals", []),
            intensity_level=intensity.get("level", 0),
            intensity_label=intensity.get("label", "neutral"),
        )

    def analyze_batch(self, texts: List[str]) -> List[SentimentResult]:
        """
        Analyze multiple texts efficiently.

        Args:
            texts: List of texts to analyze

        Returns:
            List of SentimentResult objects
        """
        kn = self._get_keyneg()

        if hasattr(kn, "analyze_batch"):
            results = kn.analyze_batch(texts)
            return [
                SentimentResult(
                    text_length=len(text),
                    word_count=len(text.split()),
                    negativity_score=r.get("negativity_score", 0.0),
                    top_sentiment=r.get("top_sentiment"),
                    sentiments=r.get("sentiments", []),
                    keywords=r.get("keywords", []),
                    categories=r.get("categories", []),
                )
                for text, r in zip(texts, results)
            ]
        else:
            # Fall back to sequential analysis
            return [self.analyze(text) for text in texts]

    def get_channel_summary(self, messages: List[str]) -> Dict[str, Any]:
        """
        Generate a sentiment summary for a channel's messages.

        Args:
            messages: List of message texts

        Returns:
            Summary dictionary with aggregated metrics
        """
        if not messages:
            return {
                "message_count": 0,
                "avg_negativity": 0.0,
                "sentiment_distribution": {},
                "top_keywords": [],
                "alerts": [],
            }

        results = self.analyze_batch(messages)

        # Aggregate sentiment scores
        negativity_scores = [r.negativity_score for r in results]
        avg_negativity = sum(negativity_scores) / len(negativity_scores)

        # Count sentiments
        sentiment_counts: Dict[str, int] = {}
        for r in results:
            if r.top_sentiment:
                sentiment_counts[r.top_sentiment] = sentiment_counts.get(r.top_sentiment, 0) + 1

        # Aggregate keywords
        keyword_counts: Dict[str, float] = {}
        for r in results:
            for kw, score in r.keywords:
                keyword_counts[kw] = keyword_counts.get(kw, 0) + score

        top_keywords = sorted(keyword_counts.items(), key=lambda x: x[1], reverse=True)[:10]

        # Check for alerts
        alerts = []
        departure_count = sum(1 for r in results if r.departure_intent)
        escalation_count = sum(1 for r in results if r.escalation_risk)

        if departure_count > 0:
            alerts.append({
                "type": "departure_intent",
                "count": departure_count,
                "severity": "warning" if departure_count < 3 else "critical",
            })

        if escalation_count > 0:
            alerts.append({
                "type": "escalation_risk",
                "count": escalation_count,
                "severity": "critical",
            })

        if avg_negativity > self.settings.alert_negativity_threshold:
            alerts.append({
                "type": "high_negativity",
                "score": avg_negativity,
                "severity": "warning",
            })

        return {
            "message_count": len(messages),
            "avg_negativity": round(avg_negativity, 3),
            "max_negativity": round(max(negativity_scores), 3),
            "sentiment_distribution": dict(sorted(
                sentiment_counts.items(),
                key=lambda x: x[1],
                reverse=True
            )[:5]),
            "top_keywords": [{"keyword": k, "score": round(s, 2)} for k, s in top_keywords],
            "alerts": alerts,
        }

    def should_alert(self, result: SentimentResult) -> Tuple[bool, List[str]]:
        """
        Check if a result should trigger an alert.

        Args:
            result: SentimentResult to check

        Returns:
            Tuple of (should_alert, list_of_reasons)
        """
        reasons = []

        if result.negativity_score >= self.settings.alert_negativity_threshold:
            reasons.append(f"High negativity ({result.negativity_score:.2f})")

        if self.settings.alert_departure_enabled and result.departure_intent:
            reasons.append(f"Departure intent detected (confidence: {result.departure_confidence:.2f})")

        if self.settings.alert_escalation_enabled and result.escalation_risk:
            reasons.append(f"Escalation risk ({result.escalation_level})")

        return len(reasons) > 0, reasons
