"""
KeyNeg for Slack
================
Real-time negative sentiment detection for Slack workspaces.

Author: Kaossara Osseni
Email: admin@grandnasser.com
"""

__version__ = "0.1.0"
__author__ = "Kaossara Osseni"

from .app import create_app
from .analyzer import SentimentAnalyzer
from .config import Settings

__all__ = ["create_app", "SentimentAnalyzer", "Settings", "__version__"]
