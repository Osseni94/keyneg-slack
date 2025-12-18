# KeyNeg for Slack

Real-time negative sentiment detection for Slack workspaces. Monitor employee feedback, detect escalation risks, and surface workplace issues before they become problems.

[![License](https://img.shields.io/badge/License-Proprietary-red)](LICENSE)

## Features

- **Channel Sentiment Monitoring** - Track sentiment trends in public channels
- **Departure Intent Detection** - Flag signals of employees considering leaving
- **Escalation Alerts** - Detect mentions of HR, legal, or public complaints
- **Slash Commands** - On-demand sentiment analysis
- **Weekly Digests** - Summarized sentiment reports
- **Privacy-First** - No message storage, analysis only

## Architecture

```
┌─────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│   Slack API     │────▶│  KeyNeg Slack    │────▶│  KeyNeg Engine  │
│  (Events/Commands)    │  (FastAPI)       │     │  (Python/Rust)  │
└─────────────────┘     └──────────────────┘     └─────────────────┘
                               │
                               ▼
                        ┌──────────────────┐
                        │   Dashboard      │
                        │   (Optional)     │
                        └──────────────────┘
```

## Installation

```bash
pip install keyneg-slack
```

Or from source:

```bash
git clone https://github.com/Osseni94/keyneg-slack
cd keyneg-slack
pip install -e .
```

## Slack App Setup

### 1. Create Slack App

1. Go to [api.slack.com/apps](https://api.slack.com/apps)
2. Click "Create New App" → "From scratch"
3. Name it "KeyNeg Sentiment" and select your workspace

### 2. Configure Permissions

Add these OAuth scopes under "OAuth & Permissions":

**Bot Token Scopes:**
- `channels:history` - Read public channel messages
- `channels:read` - View channel info
- `chat:write` - Send messages
- `commands` - Add slash commands
- `users:read` - View user info (for aggregated reports)

### 3. Enable Events

Under "Event Subscriptions":
- Enable events
- Set Request URL to `https://your-domain.com/slack/events`
- Subscribe to: `message.channels`

### 4. Add Slash Commands

Under "Slash Commands", add:

| Command | Request URL | Description |
|---------|-------------|-------------|
| `/sentiment` | `https://your-domain.com/slack/commands` | Analyze sentiment of text |
| `/mood` | `https://your-domain.com/slack/commands` | Get channel mood summary |
| `/alerts` | `https://your-domain.com/slack/commands` | Configure sentiment alerts |

### 5. Install App

Click "Install to Workspace" and authorize.

## Configuration

Create a `.env` file:

```env
# Slack credentials
SLACK_BOT_TOKEN=xoxb-your-bot-token
SLACK_SIGNING_SECRET=your-signing-secret
SLACK_APP_TOKEN=xapp-your-app-token  # For Socket Mode

# KeyNeg configuration
KEYNEG_ENGINE=python  # or 'rust' for keyneg-rs
KEYNEG_MODEL_PATH=~/.keyneg/models/all-mpnet-base-v2
KEYNEG_INDUSTRIES=tech,saas  # Optional industry taxonomies

# Alert thresholds
ALERT_NEGATIVITY_THRESHOLD=0.6
ALERT_ESCALATION_ENABLED=true
ALERT_DEPARTURE_ENABLED=true
ALERT_CHANNEL=#hr-alerts  # Where to send alerts

# Server
HOST=0.0.0.0
PORT=3000
```

## Usage

### Start the Server

```bash
# Production (with Gunicorn)
keyneg-slack start

# Development
keyneg-slack start --dev

# Socket Mode (no public URL needed)
keyneg-slack start --socket-mode
```

### Slash Commands

**Analyze text sentiment:**
```
/sentiment The new policy changes are frustrating and poorly communicated
```

**Get channel mood:**
```
/mood #engineering
```

**Configure alerts:**
```
/alerts set threshold 0.7
/alerts enable departure-detection
/alerts channel #hr-alerts
```

### Event-Based Monitoring

When enabled, KeyNeg monitors messages in configured channels and:

1. **Tracks sentiment trends** - Rolling average per channel
2. **Detects spikes** - Alerts when negativity suddenly increases
3. **Flags risk signals** - Departure intent, escalation threats
4. **Aggregates weekly** - Sends digest to configured channel

## Privacy & Security

- **No message storage** - Messages are analyzed in-memory and discarded
- **Aggregated only** - Reports show trends, not individual messages
- **Configurable scope** - Choose which channels to monitor
- **Audit logs** - Track who uses sentiment commands

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/slack/events` | POST | Slack Events API webhook |
| `/slack/commands` | POST | Slash command handler |
| `/slack/interactions` | POST | Interactive components |
| `/health` | GET | Health check |
| `/metrics` | GET | Prometheus metrics |

## Pricing

| Tier | Price | Channels | Features |
|------|-------|----------|----------|
| **Free** | $0 | 1 channel | Slash commands only |
| **Team** | $49/mo | 10 channels | + Event monitoring |
| **Business** | $199/mo | Unlimited | + Alerts, Digests |
| **Enterprise** | Contact | Unlimited | + Custom taxonomies, SSO |

## Development

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run tests
pytest

# Run linting
ruff check .

# Type checking
mypy keyneg_slack
```

## License

Proprietary - Contact admin@grandnasser.com for licensing.

## Author

**Kaossara Osseni**
[Grand Nasser Enterprises](https://grandnasser.com)
