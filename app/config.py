from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    discord_bot_token: str

    dataserver_api_key: str
    dataserver_fragment_id: str
    dataserver_secret: str
    dataserver_url: str = "https://data.prakhar.app"

    base_url: str = "https://finbot.prakhar.app"

    otp_ttl_minutes: int = 15
    session_ttl_hours: int = 3

    host: str = "0.0.0.0"
    port: int = 8000


settings = Settings()
