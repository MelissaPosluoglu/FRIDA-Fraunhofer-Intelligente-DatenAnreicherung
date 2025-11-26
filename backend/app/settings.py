import os
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """
    Central configuration class for the application.
    Values are loaded from environment variables or .env files.
    """

    # ── Environment ──────────────────────────────────────────────────────────────
    ENV: str = "development"  # Current environment (e.g., development, production)

    # ── Database ────────────────────────────────────────────────────────────────
    POSTGRES_URL: str

    # ── MinIO (Object Storage) ─────────────────────────────────────────────────
    MINIO_ENDPOINT: str
    MINIO_ACCESS_KEY: str
    MINIO_SECRET_KEY: str

    # ── Authentication / Security ──────────────────────────────────────────────
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ADMIN_USERNAME: str
    ADMIN_PASSWORD: str
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # ── LLM / Ollama ───────────────────────────────────────────────────────────
    OLLAMA_HOST: str
    OLLAMA_MODEL: str
    USE_OLLAMA: str
    OLLAMA_MODEL_AGENT: str

    # ── AI Models (OpenAI / Routing) ──────────────────────────────────────────
    MODEL_SUMMARIZER: str = "gpt-5"
    MODEL_ROUTER: str = "gpt-5"
    MODEL_AGENT: str = "gpt-5"

    # ⚠️ KEINE Defaults mehr für Secrets – alles aus .env / Environment:
    OPENAI_API_KEY: str
    AZURE_OPENAI_ENDPOINT: str
    AZURE_OPENAI_API_KEY: str
    AZURE_MODEL_BROWSER_USE: str = "gpt-4.1-2025-04-14"

    MODEL_BROWSER_USE: str = "gpt-4.1"

    # ── Model Parameters ───────────────────────────────────────────────────────
    TEMP_AGENT: float = 0.2
    MAX_TOKENS_AGENT: int = 1500

    class Config:
        # Loads environment file based on ENV (e.g. .env.development, .env.production)
        env_file = f".env.{os.getenv('ENV', 'development')}"
