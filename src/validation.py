"""Нормализация входных данных перед записью в историю."""

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import re

CURRENCIES = {"UZS", "USD", "EUR", "GBP", "RUB", "KZT"}
SYMBOLS = {"£": "GBP", "$": "USD", "€": "EUR", "₽": "RUB", "₸": "KZT"}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def normalize_time(value: str | datetime | None = None) -> str:
    if value is None:
        return utc_now()
    dt = datetime.fromisoformat(value.replace("Z", "+00:00")) if isinstance(value, str) else value
    if dt.tzinfo is None:
        raise ValueError("Дата должна содержать часовой пояс")
    return dt.astimezone(timezone.utc).isoformat(timespec="microseconds")


def normalize_price(value: object, currency: str | None = None) -> tuple[int, str]:
    """Возвращает сумму в сотых долях валюты и код валюты."""
    if value is None or not str(value).strip():
        raise ValueError("Цена отсутствует")
    text = str(value).strip()
    code = (currency or "").strip().upper()
    found = {v for symbol, v in SYMBOLS.items() if symbol in text}
    found.update(re.findall(r"\b[A-Za-z]{3}\b", text.upper()))
    if len(found) > 1 or (found and code and code not in found):
        raise ValueError("Противоречивые обозначения валюты")
    code = next(iter(found), code)
    if code not in CURRENCIES:
        raise ValueError("Неизвестная валюта, требуется проверка")
    for symbol in SYMBOLS:
        text = text.replace(symbol, "")
    text = re.sub(r"[A-Za-zА-Яа-я]+", "", text)
    text = re.sub(r"[\s\u00a0\u202f']", "", text)
    if not re.fullmatch(r"\d+(?:[.,]\d+)*", text):
        raise ValueError("Некорректная цена")
    if "." in text and "," in text:
        decimal_sep = "." if text.rfind(".") > text.rfind(",") else ","
        group_sep = "," if decimal_sep == "." else "."
        text = text.replace(group_sep, "").replace(decimal_sep, ".")
    elif "." in text or "," in text:
        sep = "." if "." in text else ","
        parts = text.split(sep)
        if all(len(p) == 3 for p in parts[1:]):
            text = "".join(parts)
        elif len(parts) == 2 and len(parts[1]) <= 2:
            text = ".".join(parts)
        else:
            raise ValueError("Неоднозначный разделитель цены")
    try:
        amount = Decimal(text).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        minor = int(amount * 100)
    except (InvalidOperation, OverflowError) as exc:
        raise ValueError("Некорректная цена") from exc
    if minor > 9_000_000_000_000_000:
        raise ValueError("Цена превышает допустимый предел")
    return minor, code


def normalize_stock(value: object) -> str:
    text = str(value or "").strip().casefold()
    if text in {"in stock", "available", "в наличии", "есть"}:
        return "in_stock"
    if text in {"out of stock", "unavailable", "нет в наличии", "нет"}:
        return "out_of_stock"
    return "unknown"
