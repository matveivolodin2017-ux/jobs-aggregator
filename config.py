"""Environment-based application configuration."""
import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    database_url: str
    hh_area: str
    telegram_bot_token: str
    poll_interval_minutes: int
    per_page: int


def _load() -> Settings:
    return Settings(
        database_url=os.getenv(
            "DATABASE_URL",
            "postgresql+psycopg2://postgres:postgres@localhost:5432/jobs",
        ),
        hh_area=os.getenv("HH_AREA", "113"),
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
        poll_interval_minutes=int(os.getenv("POLL_INTERVAL_MINUTES", "30")),
        per_page=int(os.getenv("PER_PAGE", "50")),
    )


settings = _load()
