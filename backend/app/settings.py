import os
from pydantic_settings import BaseSettings
from typing import Optional


# ─── APPLICATION SETTINGS ────────────────────────────────────────────────────────
class Settings(BaseSettings):
    """
    Central configuration class for the application.
    Values are loaded from environment variables or .env files.
    
    Notes:
    - Inherits from Pydantic's BaseSettings for validation & parsing
    - Automatically loads the environment-specific .env file
    """

    # ── Environment ──────────────────────────────────────────────────────────────
    ENV: str = "development"  # Current environment (e.g., development, production)

    # ── Database ─────────────────────────────────────────────────────────────────
    POSTGRES_URL: str         # Connection string for PostgreSQL

    # ── MinIO (Object Storage) ───────────────────────────────────────────────────
    MINIO_ENDPOINT: str       # MinIO server endpoint
    MINIO_ACCESS_KEY: str     # MinIO access key
    MINIO_SECRET_KEY: str     # MinIO secret key

    # ── Authentication / Security ────────────────────────────────────────────────
    SECRET_KEY: str           # Secret key for JWT signing
    ALGORITHM: str = "HS256"  # JWT signing algorithm
    ADMIN_USERNAME: str       # Default admin username (seeded at startup)
    ADMIN_PASSWORD: str       # Default admin password
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60  # JWT expiration in minutes

    # ── LLM / Ollama ─────────────────────────────────────────────────────────────
    OLLAMA_HOST: str          # Ollama service endpoint
    OLLAMA_MODEL: str         # Default Ollama model to use

    USE_OLLAMA: str
    OLLAMA_MODEL_AGENT:str

    # ── AI Models (OpenAI / Routing) ─────────────────────────────────────────────
    MODEL_SUMMARIZER: str = "gpt-5"   # Model for summaries
    MODEL_ROUTER: str = "gpt-5"       # Model for routing tasks
    MODEL_AGENT: str = "gpt-5"        # Main agent model
   
    OPENAI_API_KEY: str = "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"
    AZURE_OPENAI_ENDPOINT: str = "https://fhgenie-api-iao-aikido.openai.azure.com/"
    AZURE_OPENAI_API_KEY: str = "3a6a21aab5694b298040508ce15b2e6e"
    AZURE_MODEL_BROWSER_USE: str = "gpt-4.1-2025-04-14"


    MODEL_BROWSER_USE: str = "gpt-4.1"   # Model for browser-based tasks

    # ── Model Parameters ─────────────────────────────────────────────────────────
    TEMP_AGENT: float = 0.2          # Temperature for agent LLM
    MAX_TOKENS_AGENT: int = 1500     # Token limit for agent responses

    # ── Config ───────────────────────────────────────────────────────────────────
    class Config:
        # Loads environment file based on ENV (e.g. .env.development, .env.production)
        env_file = f".env.{os.getenv('ENV', 'development')}"