from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="TOBEM_", extra="ignore")

    env: Literal["dev", "production"] = "dev"
    # SQLite para começar sem instalar nada; em produção: postgresql+psycopg://...
    database_url: str = "sqlite:///./tobem.db"

    # "dev": aceita "Bearer dev:<uuid>" (só para desenvolvimento).
    # "supabase": valida o JWT do Supabase Auth.
    auth_mode: Literal["dev", "supabase"] = "dev"
    supabase_jwt_secret: str = ""  # projetos com chave HS256 (legado)
    supabase_jwks_url: str = ""  # projetos com chaves assimétricas (ES256/RS256)

    push_enabled: bool = False  # False = só registra no log
    expo_push_url: str = "https://exp.host/--/api/v2/push/send"

    terms_version: str = "2026-12-01"
    pairing_code_ttl_min: int = 30
    worker_interval_s: int = 60
    device_silent_hours: int = 26

    def assert_safe(self) -> None:
        if self.env == "production" and self.auth_mode == "dev":
            raise RuntimeError("TOBEM_AUTH_MODE=dev não pode ser usado em produção")


@lru_cache
def get_settings() -> Settings:
    return Settings()
