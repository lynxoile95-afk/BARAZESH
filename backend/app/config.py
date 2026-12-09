from __future__ import annotations

import base64
import hashlib
import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)


def _derive_fernet_key(secret: str) -> str:
    digest = hashlib.sha256(secret.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR.parent / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "ZAGROUS — Smart Trade Folder"
    app_env: str = "development"
    app_secret_key: str = os.environ.get(
        "APP_SECRET_KEY", "arena-naqsh-e-jahan-turquoise-stf-dev-secret-key-2026"
    )
    jwt_algorithm: str = "HS256"
    jwt_access_expire_minutes: int = 30
    jwt_refresh_expire_days: int = 7

    pii_fernet_key: str = ""

    database_url: str = f"sqlite:///{DATA_DIR / 'arena.db'}"
    storage_backend: str = "local_encrypted"
    upload_dir: Path = DATA_DIR / "uploads_encrypted"
    sample_docs_dir: Path = DATA_DIR / "sample_docs"
    max_upload_bytes: int = 20 * 1024 * 1024  # 20 MB

    ocr_provider: str = "local_pdf_ocr"
    azure_doc_intel_endpoint: str = ""
    azure_doc_intel_key: str = ""

    llm_provider: str = "deterministic_fallback"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-20250514"

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def effective_fernet_key(self) -> bytes:
        if self.pii_fernet_key:
            return self.pii_fernet_key.encode("ascii")
        return _derive_fernet_key(self.app_secret_key + "::fernet-v1").encode("ascii")


settings = Settings()
settings.upload_dir.mkdir(parents=True, exist_ok=True)
settings.sample_docs_dir.mkdir(parents=True, exist_ok=True)
