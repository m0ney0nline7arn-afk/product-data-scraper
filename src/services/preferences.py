"""Настройки, сохраняемые отдельно для каждого режима."""

import json
from decimal import Decimal
from src.validation import CURRENCIES


def load_preferences(repo, settings):
    values = dict(app_name=settings.app_name, currency=settings.currency,
                  change_threshold=settings.change_threshold, stale_hours=settings.stale_hours,
                  timeout=15, retries=2, delay=1, report_title="Отчёт по ценам", csv_delimiter=";")
    rows = repo.rows("SELECT value FROM app_metadata WHERE key='preferences'")
    if rows:
        values.update(json.loads(rows[0]["value"]))
    return values


def save_preferences(repo, values):
    threshold = Decimal(str(values["change_threshold"]))
    if (not values["app_name"].strip() or values["currency"] not in CURRENCIES
            or not threshold.is_finite() or threshold < 0 or values["stale_hours"] < 0
            or values["timeout"] <= 0 or not 0 <= values["retries"] <= 5 or values["delay"] < 0
            or values.get("csv_delimiter", ";") not in (";", ",")):
        raise ValueError("Некорректные настройки")
    with repo.db.connect() as conn:
        conn.execute("INSERT OR REPLACE INTO app_metadata(key,value) VALUES('preferences',?)",
                     (json.dumps(values, ensure_ascii=False),))
