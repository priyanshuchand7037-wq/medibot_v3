from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    groq_api_key: str = ''
    groq_text_model: str = 'openai/gpt-oss-20b'
    groq_vision_model: str = ''
    google_places_api_key: str = ''
    mongodb_uri: str = ''
    mongodb_db: str = 'medibot'
    firebase_web_api_key: str = ''
    frontend_url: str = 'http://127.0.0.1:5173'
    auth_cookie_secure: bool = True
    session_days: int = 7
    history_max_conversations: int = 50
    history_max_turns: int = 100
    proxy_shared_secret: str = ''
    cors_origins: str = 'http://localhost:5173,http://127.0.0.1:5173,http://127.0.0.1:4173'
    port: int = 8000
    max_upload_mb: int = 6
    rate_limit_per_minute: int = 20
    enable_private_reference: bool = False
    deployment_mode: str = 'public'
    private_reference_index: str = 'private-data/gale-v1.json'
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')


settings = Settings()
