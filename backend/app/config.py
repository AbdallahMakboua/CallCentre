from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str
    REDIS_URL: str = "redis://localhost:6379/0"
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    ANTHROPIC_API_KEY: str = ""
    STRIPE_SECRET_KEY: str = ""
    STRIPE_PUBLISHABLE_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""
    STRIPE_PRICE_FREE: str = ""
    STRIPE_PRICE_STARTER: str = ""
    STRIPE_PRICE_PROFESSIONAL: str = ""
    STRIPE_PRICE_ENTERPRISE: str = ""
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    CORS_ORIGINS: list[str] = ["http://localhost:3000"]
    SENTRY_DSN: str = ""
    AWS_REGION: str = "us-east-1"
    S3_BUCKET: str = ""
    SES_FROM_EMAIL: str = "noreply@servicedesk.local"
    SES_FROM_NAME: str = "ServiceDesk Support"
    SES_REPLY_TO_EMAIL: str = ""
    SES_CONFIGURATION_SET: str = ""
    
    # Email rate limiting (emails per minute)
    EMAIL_RATE_LIMIT_PER_MINUTE: int = 50
    EMAIL_RATE_LIMIT_BURST: int = 100
    
    # Email template settings
    EMAIL_TEMPLATE_CACHE_TTL: int = 300  # 5 minutes
    
    # Notification settings
    NOTIFICATION_BATCH_SIZE: int = 100
    NOTIFICATION_MAX_RETRIES: int = 3
    NOTIFICATION_RETRY_DELAY: int = 60  # seconds

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()


def get_settings() -> Settings:
    """Return the global settings instance (used by AI/Phase 3 modules)."""
    return settings
