"""Application settings, loaded from environment / .env.

See .env.example for all variables. Each phase is on when its key is set.
"""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Repo root = two levels up from this file (backend/app/config.py -> repo/).
_REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # App
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    cors_origins: str = "http://localhost:5173"

    # Persistence (Phase 4). Override with DB_PATH in .env if desired.
    db_path: Path = _REPO_ROOT / "data" / "talkbetter.db"
    # Keep accent-practice audio (+ its sentence) for replay / provider comparison.
    save_recordings: bool = False
    recordings_dir: Path = _REPO_ROOT / "data" / "recordings"
    # Built frontend served by the backend when present (see main.py).
    frontend_dist: Path = _REPO_ROOT / "frontend" / "dist"
    # Where the API keys live, only for hints in messages (the Pi service sets
    # KEYS_FILE=/etc/talkbetter/env).
    keys_file: str = "backend/.env"

    # Transcription (Phase 1)
    transcription_provider: str = "groq"     # only "groq" for now
    # Groq provider: Whisper hosted by Groq
    groq_api_key: str = ""
    groq_whisper_model: str = "whisper-large-v3-turbo"

    # LLM (Phase 2)
    llm_provider: str = "anthropic"          # only "anthropic" for now
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-5-5"

    # Pronunciation / accent (Phase 3)
    pronunciation_provider: str = "azure"    # only "azure" for now
    azure_speech_key: str = ""
    azure_speech_region: str = ""
    # Experimental American-accent score; off when the file is missing. Empty =
    # models/commonaccent-ecapa.onnx next to the database.
    accent_model_path: Path | None = None

    @property
    def accent_model_file(self) -> Path:
        return self.accent_model_path or self.db_path.parent / "models" / "commonaccent-ecapa.onnx"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
