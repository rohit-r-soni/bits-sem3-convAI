"""Runtime configuration, read from environment variables (optionally via a .env file).

Every setting has a safe default so the app runs offline with no configuration at all.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

try:  # python-dotenv is optional
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover
    pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _today_from_env() -> date | None:
    raw = os.getenv("ASSISTANT_TODAY", "").strip()
    return date.fromisoformat(raw) if raw else None


@dataclass
class Settings:
    # "rule" = deterministic offline NLU (default, used by tests); "llm" = Claude structured outputs.
    nlu_backend: str = field(default_factory=lambda: os.getenv("NLU_BACKEND", "rule").strip().lower())
    llm_model: str = field(default_factory=lambda: os.getenv("LLM_MODEL", "claude-opus-5-5"))
    llm_effort: str = field(default_factory=lambda: os.getenv("LLM_EFFORT", "low"))
    data_dir: Path = field(default_factory=lambda: Path(os.getenv("DATA_DIR", PROJECT_ROOT / "data")))
    runtime_dir: Path = field(default_factory=lambda: Path(os.getenv("RUNTIME_DIR", PROJECT_ROOT / "runtime")))
    # Fixed "today" makes date resolution reproducible (e.g. ASSISTANT_TODAY=2026-12-08).
    fixed_today: date | None = field(default_factory=_today_from_env)

    def today(self) -> date:
        return self.fixed_today or date.today()


def get_settings() -> Settings:
    return Settings()
