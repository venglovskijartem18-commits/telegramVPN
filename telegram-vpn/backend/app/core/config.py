from pydantic_settings import BaseSettings, SettingsConfigDict
from functools import lru_cache


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "TelegramVPN"
    app_env: str = "production"
    debug: bool = False
    secret_key: str = "change-me"
    api_url: str = "http://localhost:8000"
    web_url: str = "http://localhost:3000"

    database_url: str = "postgresql+asyncpg://vpn_user:password@localhost:5432/telegram_vpn"
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret_key: str = "change-me-jwt"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30
    jwt_refresh_token_expire_days: int = 30

    telegram_bot_token: str = ""
    telegram_bot_username: str = ""
    telegram_payment_provider_token: str = ""
    telegram_webhook_url: str = ""
    telegram_login_widget_domain: str = "localhost"

    wg_interface: str = "wg0"
    wg_port: int = 51820
    wg_network: str = "10.8.0.0/24"
    wg_dns: str = "1.1.1.1,8.8.8.8"
    wg_server_public_key: str = ""
    wg_server_private_key: str = ""

    stripe_secret_key: str = ""
    stripe_webhook_secret: str = ""

    admin_telegram_ids: str = ""
    admin_email: str = "admin@localhost"
    admin_password: str = "admin"

    rate_limit_per_minute: int = 60
    totp_issuer: str = "TelegramVPN"
    backup_enabled: bool = True
    backup_retention_days: int = 30

    @property
    def admin_ids(self) -> list[int]:
        if not self.admin_telegram_ids:
            return []
        return [int(x.strip()) for x in self.admin_telegram_ids.split(",") if x.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
