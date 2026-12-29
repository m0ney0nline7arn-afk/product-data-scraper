"""Выбор отдельной базы для каждого режима."""

from contextlib import closing
from pathlib import Path
import sqlite3

from src.storage import Database


def open_mode_database(settings, mode):
    real = Path(settings.database).resolve()
    demo = Path(settings.demo_database).resolve()
    if real == demo:
        raise ValueError("Рабочая и демонстрационная базы должны быть разными файлами")
    if mode == "demo":
        from src.demo.seed import require_demo
        return Database(require_demo(demo))
    if mode != "real":
        raise ValueError("Неизвестный режим")
    if real.exists():
        with closing(sqlite3.connect(real.as_uri() + "?mode=ro", uri=True)) as conn:
            has_metadata = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='app_metadata'"
            ).fetchone()
            if has_metadata:
                row = conn.execute("SELECT value FROM app_metadata WHERE key='data_mode'").fetchone()
                if not row or row[0] != "real":
                    raise ValueError("Демонстрационная база недоступна в рабочем режиме")
    return Database(real)
