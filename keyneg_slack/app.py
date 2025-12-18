"""
Main Slack application setup.
"""

import logging
from typing import Optional
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler
from slack_bolt.adapter.fastapi import SlackRequestHandler
from fastapi import FastAPI, Request

from .config import Settings, get_settings
from .analyzer import SentimentAnalyzer
from .handlers import register_handlers

logger = logging.getLogger(__name__)


def create_bolt_app(settings: Optional[Settings] = None) -> App:
    """
    Create and configure the Slack Bolt app.

    Args:
        settings: Application settings. Uses global settings if not provided.

    Returns:
        Configured Slack Bolt App
    """
    settings = settings or get_settings()

    # Create Bolt app
    app = App(
        token=settings.slack_bot_token,
        signing_secret=settings.slack_signing_secret,
    )

    # Create analyzer
    analyzer = SentimentAnalyzer(settings)

    # Register handlers
    register_handlers(app, analyzer, settings)

    return app


def create_app(settings: Optional[Settings] = None) -> FastAPI:
    """
    Create FastAPI application with Slack integration.

    Args:
        settings: Application settings. Uses global settings if not provided.

    Returns:
        Configured FastAPI application
    """
    settings = settings or get_settings()

    # Create FastAPI app
    fastapi_app = FastAPI(
        title="KeyNeg Slack",
        description="Real-time negative sentiment detection for Slack",
        version="0.1.0",
    )

    # Create Bolt app
    bolt_app = create_bolt_app(settings)

    # Create handler for FastAPI
    handler = SlackRequestHandler(bolt_app)

    # Routes
    @fastapi_app.post("/slack/events")
    async def slack_events(request: Request):
        """Handle Slack Events API."""
        return await handler.handle(request)

    @fastapi_app.post("/slack/commands")
    async def slack_commands(request: Request):
        """Handle Slack slash commands."""
        return await handler.handle(request)

    @fastapi_app.post("/slack/interactions")
    async def slack_interactions(request: Request):
        """Handle Slack interactive components."""
        return await handler.handle(request)

    @fastapi_app.get("/health")
    async def health():
        """Health check endpoint."""
        return {"status": "healthy", "service": "keyneg-slack"}

    @fastapi_app.get("/")
    async def root():
        """Root endpoint."""
        return {
            "service": "KeyNeg Slack",
            "version": "0.1.0",
            "docs": "https://grandnasser.com/docs/keyneg-slack",
        }

    return fastapi_app


def run_socket_mode(settings: Optional[Settings] = None):
    """
    Run the app in Socket Mode (no public URL needed).

    Useful for development and testing.
    """
    settings = settings or get_settings()

    if not settings.slack_app_token:
        raise ValueError("SLACK_APP_TOKEN required for Socket Mode")

    bolt_app = create_bolt_app(settings)
    handler = SocketModeHandler(bolt_app, settings.slack_app_token)

    logger.info("Starting KeyNeg Slack in Socket Mode...")
    handler.start()


def run_server(settings: Optional[Settings] = None):
    """Run the FastAPI server."""
    import uvicorn

    settings = settings or get_settings()
    app = create_app(settings)

    logger.info(f"Starting KeyNeg Slack server on {settings.host}:{settings.port}")
    uvicorn.run(
        app,
        host=settings.host,
        port=settings.port,
        log_level="debug" if settings.debug else "info",
    )
