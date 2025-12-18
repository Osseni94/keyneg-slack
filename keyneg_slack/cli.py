"""
Command-line interface for KeyNeg Slack.
"""

import argparse
import logging
import sys

from . import __version__


def setup_logging(debug: bool = False):
    """Configure logging."""
    level = logging.DEBUG if debug else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="KeyNeg Slack - Real-time sentiment detection for Slack",
        prog="keyneg-slack",
    )

    parser.add_argument(
        "--version", "-v",
        action="version",
        version=f"keyneg-slack {__version__}",
    )

    subparsers = parser.add_subparsers(dest="command", help="Commands")

    # Start command
    start_parser = subparsers.add_parser("start", help="Start the server")
    start_parser.add_argument(
        "--socket-mode", "-s",
        action="store_true",
        help="Run in Socket Mode (no public URL needed)",
    )
    start_parser.add_argument(
        "--dev", "-d",
        action="store_true",
        help="Run in development mode with debug logging",
    )
    start_parser.add_argument(
        "--host",
        default="0.0.0.0",
        help="Host to bind to (default: 0.0.0.0)",
    )
    start_parser.add_argument(
        "--port", "-p",
        type=int,
        default=3000,
        help="Port to listen on (default: 3000)",
    )

    # Test command
    test_parser = subparsers.add_parser("test", help="Test sentiment analysis")
    test_parser.add_argument(
        "text",
        nargs="?",
        default="I'm frustrated with the lack of communication",
        help="Text to analyze",
    )

    # Config command
    config_parser = subparsers.add_parser("config", help="Show configuration")

    args = parser.parse_args()

    if args.command == "start":
        setup_logging(debug=args.dev)

        from .config import get_settings
        settings = get_settings()

        if args.dev:
            settings.debug = True
        if args.host:
            settings.host = args.host
        if args.port:
            settings.port = args.port

        if args.socket_mode:
            from .app import run_socket_mode
            run_socket_mode(settings)
        else:
            from .app import run_server
            run_server(settings)

    elif args.command == "test":
        setup_logging()
        print(f"Analyzing: {args.text}\n")

        from .analyzer import SentimentAnalyzer
        analyzer = SentimentAnalyzer()
        result = analyzer.analyze(args.text)

        print(f"Negativity Score: {result.negativity_score:.2f}")
        print(f"Top Sentiment: {result.top_sentiment}")
        print(f"Keywords: {[k[0] for k in result.keywords[:5]]}")

        if result.departure_intent:
            print(f"\n[!] Departure intent detected (confidence: {result.departure_confidence:.2f})")
        if result.escalation_risk:
            print(f"\n[!] Escalation risk: {result.escalation_level}")

    elif args.command == "config":
        try:
            from .config import get_settings
            settings = get_settings()
            print("Current Configuration:")
            print(f"  Engine: {settings.keyneg_engine}")
            print(f"  Industries: {settings.industries_list or 'default'}")
            print(f"  Alert Threshold: {settings.alert_negativity_threshold}")
            print(f"  Departure Detection: {settings.alert_departure_enabled}")
            print(f"  Escalation Detection: {settings.alert_escalation_enabled}")
            print(f"  Alert Channel: {settings.alert_channel or 'not set'}")
        except Exception as e:
            print(f"Error loading config: {e}")
            print("Make sure .env file exists with required variables.")
            sys.exit(1)

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
