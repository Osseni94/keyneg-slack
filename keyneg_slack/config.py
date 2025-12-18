"""
Configuration settings for KeyNeg Slack.
"""

from typing import Optional, List
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Slack credentials
    slack_bot_token: str = Field(..., env="SLACK_BOT_TOKEN")
    slack_signing_secret: str = Field(..., env="SLACK_SIGNING_SECRET")
    slack_app_token: Optional[str] = Field(None, env="SLACK_APP_TOKEN")

    # KeyNeg configuration
    keyneg_engine: str = Field("python", env="KEYNEG_ENGINE")  # 'python' or 'rust'
    keyneg_model_path: Optional[str] = Field(None, env="KEYNEG_MODEL_PATH")
    keyneg_industries: List[str] = Field(default_factory=list, env="KEYNEG_INDUSTRIES")
    keyneg_extend_default: bool = Field(True, env="KEYNEG_EXTEND_DEFAULT")

    # Alert configuration
    alert_negativity_threshold: float = Field(0.6, env="ALERT_NEGATIVITY_THRESHOLD")
    alert_escalation_enabled: bool = Field(True, env="ALERT_ESCALATION_ENABLED")
    alert_departure_enabled: bool = Field(True, env="ALERT_DEPARTURE_ENABLED")
    alert_channel: Optional[str] = Field(None, env="ALERT_CHANNEL")

    # Monitoring configuration
    monitored_channels: List[str] = Field(default_factory=list, env="MONITORED_CHANNELS")
    excluded_users: List[str] = Field(default_factory=list, env="EXCLUDED_USERS")  # Bot users, etc.

    # Server configuration
    host: str = Field("0.0.0.0", env="HOST")
    port: int = Field(3000, env="PORT")
    debug: bool = Field(False, env="DEBUG")

    # Rate limiting
    free_tier_daily_limit: int = Field(100, env="FREE_TIER_DAILY_LIMIT")
    team_tier_daily_limit: int = Field(1000, env="TEAM_TIER_DAILY_LIMIT")

    # Privacy settings
    log_messages: bool = Field(False, env="LOG_MESSAGES")  # Never log actual messages
    anonymize_users: bool = Field(True, env="ANONYMIZE_USERS")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"

    @property
    def industries_list(self) -> List[str]:
        """Parse industries from comma-separated string or list."""
        if isinstance(self.keyneg_industries, str):
            return [i.strip() for i in self.keyneg_industries.split(",") if i.strip()]
        return self.keyneg_industries


# Global settings instance
_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Get or create settings instance."""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
