import os
from .settings import Settings


# ─── LOAD APPLICATION SETTINGS ───────────────────────────────────────────────────
def load_settings() -> Settings:
    """
    Load application settings from an environment-specific .env file.

    - Reads ENV from environment variables (default: "development")
    - Constructs filename like ".env.development", ".env.production", etc.
    - Uses Pydantic Settings to parse and validate the config
    """
    env = os.getenv("ENV", "development")  # Default environment: development
    env_file = f".env.{env}"
    return Settings(_env_file=env_file)


# ─── SINGLETON SETTINGS INSTANCE ─────────────────────────────────────────────────
# Import this throughout the app to access configuration values
settings = load_settings()
