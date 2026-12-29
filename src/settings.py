"""Настройки приложения из переменных окружения."""

from dataclasses import dataclass
import os
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    app_name: str = "Мониторинг цен"
    logo_path: str = ""
    database: Path = Path("data/real.sqlite3")
    demo_database: Path = Path("data/demo.sqlite3")
    currency: str = "UZS"
    change_threshold: str = "5"
    stale_hours: int = 24

    @classmethod
    def from_env(cls):
        return cls(
            app_name=os.getenv("PDS_APP_NAME", "Мониторинг цен"),
            logo_path=os.getenv("PDS_LOGO_PATH", ""),
            database=Path(os.getenv("PDS_DATABASE", "data/real.sqlite3")),
            demo_database=Path(os.getenv("PDS_DEMO_DATABASE", "data/demo.sqlite3")),
            currency=os.getenv("PDS_CURRENCY", "UZS"),
            change_threshold=os.getenv("PDS_CHANGE_THRESHOLD", "5"),
            stale_hours=int(os.getenv("PDS_STALE_HOURS", "24")),
        )
