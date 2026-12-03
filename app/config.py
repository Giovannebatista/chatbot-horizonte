from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    xai_api_key: str
    xai_base_url: str = "https://api.x.ai/v1"
    xai_model: str = "grok-4"
    # Modelo reserva: usado quando o principal falha (503, 429, 404...). Vazio = desligado.
    xai_fallback_model: str = ""
    supabase_url: str
    supabase_key: str
    history_limit: int = 10
    dashboard_user: str = ""
    dashboard_password: str = ""
    auth_secret: str = ""
    auth_token_hours: int = 8
    # Login do painel (gerência). Vazio = login desativado e painel bloqueado.
    dashboard_user: str = ""
    dashboard_password: str = ""
    auth_secret: str = ""          # assina os tokens; gere com: python -c "import secrets; print(secrets.token_hex(32))"
    auth_token_hours: int = 8


@lru_cache
def get_settings() -> Settings:
    return Settings()
