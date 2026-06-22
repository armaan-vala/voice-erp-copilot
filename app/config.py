"""Central configuration — loads from .env via pydantic-settings."""

from pathlib import Path
from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = BASE_DIR / "erp.db"

# Push .env values into os.environ so plain os.getenv() (used in app/tts.py) also sees them.
load_dotenv(BASE_DIR / ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Groq
    groq_api_key: str = ""
    groq_model: str = "llama-3.3-70b-versatile"

    # Database
    database_url: str = f"sqlite:///{DB_PATH}"

    # App
    app_env: str = "development"
    api_host: str = "127.0.0.1"
    api_port: int = 8000


settings = Settings()
