"""Konfigurasi lingkungan SUARA UINAM (Materi 3: Git Environment Config).

Membaca variabel dari file .env menggunakan python-dotenv tanpa
pernah mencetak atau mengekspos nilai rahasia seperti SECRET_TOKEN.
"""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

# Muat .env dari root proyek (suara-uinam/.env) jika tersedia
PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_PATH = PROJECT_ROOT / ".env"
if ENV_PATH.exists():
    load_dotenv(dotenv_path=ENV_PATH, override=False)
else:
    load_dotenv(override=False)


class Settings:
    """Konfigurasi aplikasi berbasis environment variables."""

    def __init__(self) -> None:
        self.app_name: str = os.getenv("APP_NAME", "SUARA UINAM")
        self.app_env: str = os.getenv("APP_ENV", "development")
        self.debug: bool = os.getenv("DEBUG", "false").lower() == "true"

        # Secret token wajib dibaca dari environment (tidak dicetak ke log)
        self.secret_token: str = os.getenv(
            "SECRET_TOKEN",
            "dev-only-change-in-production-suara-uinam-key",
        )
        self.jwt_expire_minutes: int = int(os.getenv("JWT_EXPIRE_MINUTES", "120"))

        # Konfigurasi MySQL
        self.db_driver: str = os.getenv("DB_DRIVER", "mysql+pymysql")
        self.db_host: str = os.getenv("DB_HOST", "127.0.0.1")
        self.db_port: str = os.getenv("DB_PORT", "3306")
        self.db_name: str = os.getenv("DB_NAME", "suara_uinam")
        self.db_user: str = os.getenv("DB_USER", "root")
        self.db_password: str = os.getenv("DB_PASSWORD", "")

        explicit_url = os.getenv("DATABASE_URL", "").strip()
        if explicit_url:
            self.database_url: str = explicit_url
        else:
            self.database_url = (
                f"{self.db_driver}://{self.db_user}:{self.db_password}"
                f"@{self.db_host}:{self.db_port}/{self.db_name}?charset=utf8mb4"
            )

        # CORS
        raw_origins = os.getenv(
            "CORS_ORIGINS",
            "http://localhost:3000,http://127.0.0.1:3000,http://localhost:8000",
        )
        self.cors_origins: list[str] = [
            o.strip() for o in raw_origins.split(",") if o.strip()
        ]

        # AI Evaluator & Resilience
        self.ai_provider: str = os.getenv("AI_PROVIDER", "mock")
        self.ai_max_retries: int = int(os.getenv("AI_MAX_RETRIES", "3"))
        self.ai_backoff_base_seconds: float = float(
            os.getenv("AI_BACKOFF_BASE_SECONDS", "0.25")
        )
        self.ai_timeout_seconds: float = float(os.getenv("AI_TIMEOUT_SECONDS", "5.0"))

        # Direktori log
        self.logs_dir: Path = PROJECT_ROOT / "logs"
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.resilience_log_file: Path = self.logs_dir / "resilience_events.jsonl"

    def masked_secret_status(self) -> dict[str, object]:
        """Mengembalikan status konfigurasi rahasia secara aman tanpa nilai asli."""
        configured = bool(os.getenv("SECRET_TOKEN"))
        return {
            "secret_token_configured": configured,
            "secret_token_length": len(self.secret_token),
            "app_env": self.app_env,
            "db_backend": "sqlite" if self.database_url.startswith("sqlite") else "mysql",
        }


settings = Settings()
