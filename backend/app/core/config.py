import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

# Load local .env if present
_env_file = Path(__file__).resolve().parent.parent.parent / ".env"
if _env_file.exists():
    load_dotenv(dotenv_path=_env_file)
else:
    load_dotenv()


@dataclass
class Settings:
    """Application runtime configuration settings."""

    security_file: str = os.getenv("SECURITY_FILE", ".dineflow-security.json")
    app_name: str = os.getenv("APP_NAME", "DineFlow AI API")
    app_version: str = os.getenv("APP_VERSION", "0.1.0")
    api_host: str = os.getenv("API_HOST", "127.0.0.1")
    api_port: int = int(os.getenv("API_PORT", "8000"))
    database_path: str = os.getenv("DATABASE_PATH", "dineflow.db")
    gst_rate_percent: int = int(os.getenv("GST_RATE_PERCENT", "5"))
    ollama_base_url: str = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3.2:1b")
    ollama_timeout_seconds: float = float(os.getenv("OLLAMA_TIMEOUT_SECONDS", "30.0"))


settings = Settings()
