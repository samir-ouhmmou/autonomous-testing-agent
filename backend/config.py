from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()


def _parse_csv(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def _parse_bool(raw: str, default: bool = True) -> bool:
    if not raw:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


class Settings(BaseModel):
    llm_provider: str = Field(default_factory=lambda: os.getenv("LLM_PROVIDER", "auto").strip().lower())
    llm_api_key: str = Field(default_factory=lambda: os.getenv("LLM_API_KEY", "").strip())
    llm_model: str = Field(default_factory=lambda: os.getenv("LLM_MODEL", "gemini-2.5-flash").strip())
    database_url: str = Field(
        default_factory=lambda: os.getenv("DATABASE_URL", "sqlite:///./testing_agent.db").strip()
    )
    allowed_hosts: list[str] = Field(
        default_factory=lambda: _parse_csv(os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1"))
    )
    headless: bool = Field(default_factory=lambda: _parse_bool(os.getenv("HEADLESS", "true"), True))
    step_timeout_ms: int = Field(default_factory=lambda: int(os.getenv("STEP_TIMEOUT_MS", "10000")))
    test_timeout_seconds: int = Field(default_factory=lambda: int(os.getenv("TEST_TIMEOUT_SECONDS", "60")))
    max_steps_per_test: int = Field(default_factory=lambda: int(os.getenv("MAX_STEPS_PER_TEST", "15")))
    code_timeout_seconds: int = Field(default_factory=lambda: int(os.getenv("CODE_TIMEOUT_SECONDS", "8")))
    reports_dir: Path = Field(default_factory=lambda: Path(os.getenv("REPORTS_DIR", "reports")))
    cors_origins: list[str] = Field(
        default_factory=lambda: _parse_csv(
            os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
        )
    )

    @property
    def sqlite_path(self) -> str:
        prefix = "sqlite:///"
        if self.database_url.startswith(prefix):
            return self.database_url[len(prefix):]
        return self.database_url


def get_settings() -> Settings:
    return Settings()
