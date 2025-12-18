"""
Slack event and command handlers.
"""

import logging
from typing import Dict, Any, Optional
from slack_bolt import App, Ack, Say, Respond
from slack_sdk import WebClient

from .analyzer import SentimentAnalyzer, SentimentResult
from .config import Settings, get_settings

logger = logging.getLogger(__name__)


def register_handlers(app: App, analyzer: SentimentAnalyzer, settings: Settings):
    """Register all Slack handlers with the app."""

    # ==========================================================================
    # Slash Commands
    # ==========================================================================

    @app.command("/sentiment")
    def handle_sentiment_command(ack: Ack, respond: Respond, command: Dict[str, Any]):
        """
        Handle /sentiment command.

        Usage: /sentiment <text to analyze>
        """
        ack()

        text = command.get("text", "").strip()
        if not text:
            respond({
                "response_type": "ephemeral",
                "text": "Please provide text to analyze.\nUsage: `/sentiment Your text here`",
            })
            return

        # Analyze
        result = analyzer.analyze(text)

        # Format response
        blocks = _format_sentiment_response(result, text[:100])

        respond({
            "response_type": "ephemeral",  # Only visible to user who invoked
            "blocks": blocks,
        })

    @app.command("/mood")
    def handle_mood_command(
        ack: Ack, respond: Respond, command: Dict[str, Any], client: WebClient
    ):
        """
        Handle /mood command - get channel sentiment summary.

        Usage: /mood [#channel]
        """
        ack()

        channel_arg = command.get("text", "").strip()
        channel_id = command.get("channel_id")

        # Parse channel mention if provided
        if channel_arg.startswith("<#"):
            # Format: <#C1234567|channel-name>
            channel_id = channel_arg.split("|")[0].replace("<#", "")
        elif channel_arg:
            respond({
                "response_type": "ephemeral",
                "text": f"Invalid channel format. Use: `/mood #channel-name`",
            })
            return

        try:
            # Fetch recent messages
            result = client.conversations_history(
                channel=channel_id,
                limit=50,  # Last 50 messages
            )

            messages = [
                msg.get("text", "")
                for msg in result.get("messages", [])
                if msg.get("text") and not msg.get("bot_id")  # Exclude bot messages
            ]

            if not messages:
                respond({
                    "response_type": "ephemeral",
                    "text": "No recent messages found in this channel.",
                })
                return

            # Get summary
            summary = analyzer.get_channel_summary(messages)

            # Format response
            blocks = _format_mood_response(summary, channel_id)

            respond({
                "response_type": "ephemeral",
                "blocks": blocks,
            })

        except Exception as e:
            logger.error(f"Error fetching channel history: {e}")
            respond({
                "response_type": "ephemeral",
                "text": f"Error: Could not access channel. Make sure the bot is invited to the channel.",
            })

    @app.command("/alerts")
    def handle_alerts_command(ack: Ack, respond: Respond, command: Dict[str, Any]):
        """
        Handle /alerts command - configure sentiment alerts.

        Usage:
            /alerts status
            /alerts set threshold <value>
            /alerts enable|disable departure-detection
            /alerts enable|disable escalation-detection
            /alerts channel #channel-name
        """
        ack()

        args = command.get("text", "").strip().split()

        if not args or args[0] == "status":
            # Show current settings
            blocks = _format_alerts_status(settings)
            respond({"response_type": "ephemeral", "blocks": blocks})
            return

        # Handle sub-commands
        subcommand = args[0].lower()

        if subcommand == "set" and len(args) >= 3:
            if args[1] == "threshold":
                try:
                    threshold = float(args[2])
                    settings.alert_negativity_threshold = threshold
                    respond({
                        "response_type": "ephemeral",
                        "text": f"Alert threshold set to {threshold}",
                    })
                except ValueError:
                    respond({
                        "response_type": "ephemeral",
                        "text": "Invalid threshold value. Use a number between 0 and 1.",
                    })
            return

        if subcommand in ("enable", "disable") and len(args) >= 2:
            enabled = subcommand == "enable"
            feature = args[1].lower()

            if feature == "departure-detection":
                settings.alert_departure_enabled = enabled
                respond({
                    "response_type": "ephemeral",
                    "text": f"Departure detection {'enabled' if enabled else 'disabled'}",
                })
            elif feature == "escalation-detection":
                settings.alert_escalation_enabled = enabled
                respond({
                    "response_type": "ephemeral",
                    "text": f"Escalation detection {'enabled' if enabled else 'disabled'}",
                })
            else:
                respond({
                    "response_type": "ephemeral",
                    "text": f"Unknown feature: {feature}",
                })
            return

        respond({
            "response_type": "ephemeral",
            "text": "Usage:\n"
                   "`/alerts status` - View current settings\n"
                   "`/alerts set threshold 0.6` - Set negativity threshold\n"
                   "`/alerts enable departure-detection` - Enable departure alerts\n"
                   "`/alerts disable escalation-detection` - Disable escalation alerts",
        })

    # ==========================================================================
    # Event Handlers
    # ==========================================================================

    @app.event("message")
    def handle_message_event(event: Dict[str, Any], client: WebClient):
        """
        Handle message events for real-time monitoring.

        Only processes messages in monitored channels.
        """
        # Skip bot messages
        if event.get("bot_id") or event.get("subtype"):
            return

        channel_id = event.get("channel")
        text = event.get("text", "")
        user_id = event.get("user")

        # Check if channel is monitored
        if settings.monitored_channels and channel_id not in settings.monitored_channels:
            return

        # Check if user is excluded
        if user_id in settings.excluded_users:
            return

        # Skip short messages
        if len(text) < 20:
            return

        # Analyze
        result = analyzer.analyze(text)

        # Check for alerts
        should_alert, reasons = analyzer.should_alert(result)

        if should_alert and settings.alert_channel:
            _send_alert(client, settings.alert_channel, result, reasons, channel_id, user_id)

    # ==========================================================================
    # App Home
    # ==========================================================================

    @app.event("app_home_opened")
    def handle_app_home_opened(client: WebClient, event: Dict[str, Any]):
        """Handle App Home tab opened."""
        user_id = event.get("user")

        blocks = [
            {
                "type": "header",
                "text": {"type": "plain_text", "text": "KeyNeg Sentiment Analysis"}
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": "Welcome to KeyNeg! Analyze sentiment in your Slack workspace."
                }
            },
            {"type": "divider"},
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": "*Available Commands:*\n"
                           "• `/sentiment <text>` - Analyze sentiment of text\n"
                           "• `/mood [#channel]` - Get channel mood summary\n"
                           "• `/alerts` - Configure sentiment alerts"
                }
            },
            {"type": "divider"},
            {
                "type": "context",
                "elements": [
                    {
                        "type": "mrkdwn",
                        "text": "Powered by <https://grandnasser.com|Grand Nasser Enterprises>"
                    }
                ]
            }
        ]

        client.views_publish(
            user_id=user_id,
            view={"type": "home", "blocks": blocks}
        )


# ==============================================================================
# Helper Functions
# ==============================================================================

def _format_sentiment_response(result: SentimentResult, preview: str) -> list:
    """Format sentiment analysis result as Slack blocks."""

    # Sentiment emoji based on score
    if result.negativity_score >= 0.7:
        emoji = ":rotating_light:"
        color = "danger"
    elif result.negativity_score >= 0.5:
        emoji = ":warning:"
        color = "warning"
    elif result.negativity_score >= 0.3:
        emoji = ":neutral_face:"
        color = "neutral"
    else:
        emoji = ":white_check_mark:"
        color = "good"

    blocks = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": f"{emoji} Sentiment Analysis"}
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*Text:* _{preview}{'...' if len(preview) == 100 else ''}_"
            }
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Negativity Score:*\n{result.negativity_score:.2f}"},
                {"type": "mrkdwn", "text": f"*Top Sentiment:*\n{result.top_sentiment or 'N/A'}"},
            ]
        },
    ]

    # Add keywords if present
    if result.keywords:
        keywords_str = ", ".join([f"`{k[0]}`" for k in result.keywords[:5]])
        blocks.append({
            "type": "section",
            "text": {"type": "mrkdwn", "text": f"*Keywords:* {keywords_str}"}
        })

    # Add detection alerts
    alerts = []
    if result.departure_intent:
        alerts.append(f":door: Departure intent detected (confidence: {result.departure_confidence:.2f})")
    if result.escalation_risk:
        alerts.append(f":warning: Escalation risk: {result.escalation_level}")

    if alerts:
        blocks.append({"type": "divider"})
        blocks.append({
            "type": "section",
            "text": {"type": "mrkdwn", "text": "*Alerts:*\n" + "\n".join(alerts)}
        })

    return blocks


def _format_mood_response(summary: Dict[str, Any], channel_id: str) -> list:
    """Format channel mood summary as Slack blocks."""

    # Overall mood emoji
    avg_neg = summary["avg_negativity"]
    if avg_neg >= 0.6:
        mood_emoji = ":rotating_light:"
        mood_text = "Concerning"
    elif avg_neg >= 0.4:
        mood_emoji = ":warning:"
        mood_text = "Slightly Negative"
    elif avg_neg >= 0.2:
        mood_emoji = ":neutral_face:"
        mood_text = "Neutral"
    else:
        mood_emoji = ":white_check_mark:"
        mood_text = "Positive"

    blocks = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": f"{mood_emoji} Channel Mood: {mood_text}"}
        },
        {
            "type": "section",
            "text": {"type": "mrkdwn", "text": f"Analysis of <#{channel_id}> (last {summary['message_count']} messages)"}
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Avg Negativity:*\n{summary['avg_negativity']:.2f}"},
                {"type": "mrkdwn", "text": f"*Max Negativity:*\n{summary['max_negativity']:.2f}"},
            ]
        },
    ]

    # Top sentiments
    if summary["sentiment_distribution"]:
        sentiments_str = "\n".join([
            f"• {s}: {c}" for s, c in list(summary["sentiment_distribution"].items())[:5]
        ])
        blocks.append({
            "type": "section",
            "text": {"type": "mrkdwn", "text": f"*Top Sentiments:*\n{sentiments_str}"}
        })

    # Top keywords
    if summary["top_keywords"]:
        keywords_str = ", ".join([f"`{k['keyword']}`" for k in summary["top_keywords"][:5]])
        blocks.append({
            "type": "section",
            "text": {"type": "mrkdwn", "text": f"*Top Keywords:* {keywords_str}"}
        })

    # Alerts
    if summary["alerts"]:
        blocks.append({"type": "divider"})
        alert_items = []
        for alert in summary["alerts"]:
            if alert["type"] == "departure_intent":
                alert_items.append(f":door: {alert['count']} departure signals detected")
            elif alert["type"] == "escalation_risk":
                alert_items.append(f":warning: {alert['count']} escalation risks detected")
            elif alert["type"] == "high_negativity":
                alert_items.append(f":rotating_light: High negativity score ({alert['score']:.2f})")

        blocks.append({
            "type": "section",
            "text": {"type": "mrkdwn", "text": "*Alerts:*\n" + "\n".join(alert_items)}
        })

    return blocks


def _format_alerts_status(settings: Settings) -> list:
    """Format alerts configuration status."""
    return [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": "Alert Configuration"}
        },
        {
            "type": "section",
            "fields": [
                {
                    "type": "mrkdwn",
                    "text": f"*Negativity Threshold:*\n{settings.alert_negativity_threshold}"
                },
                {
                    "type": "mrkdwn",
                    "text": f"*Alert Channel:*\n{settings.alert_channel or 'Not set'}"
                },
                {
                    "type": "mrkdwn",
                    "text": f"*Departure Detection:*\n{'Enabled' if settings.alert_departure_enabled else 'Disabled'}"
                },
                {
                    "type": "mrkdwn",
                    "text": f"*Escalation Detection:*\n{'Enabled' if settings.alert_escalation_enabled else 'Disabled'}"
                },
            ]
        },
    ]


def _send_alert(
    client: WebClient,
    alert_channel: str,
    result: SentimentResult,
    reasons: list,
    source_channel: str,
    user_id: str,
):
    """Send an alert to the configured alert channel."""
    blocks = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": ":rotating_light: Sentiment Alert"}
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*Channel:* <#{source_channel}>\n*Reasons:*\n" + "\n".join([f"• {r}" for r in reasons])
            }
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Negativity:*\n{result.negativity_score:.2f}"},
                {"type": "mrkdwn", "text": f"*Top Sentiment:*\n{result.top_sentiment or 'N/A'}"},
            ]
        },
        {
            "type": "context",
            "elements": [
                {"type": "mrkdwn", "text": "User details anonymized for privacy"}
            ]
        }
    ]

    try:
        client.chat_postMessage(
            channel=alert_channel,
            blocks=blocks,
            text=f"Sentiment alert from #{source_channel}",
        )
    except Exception as e:
        logger.error(f"Failed to send alert: {e}")
