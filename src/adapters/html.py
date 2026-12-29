"""Извлечение из разрешённых HTML-источников с ограниченными повторами."""

import json
import time
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup
from soupsieve import SelectorSyntaxError
from src.parser import parse_products

DEMO_SCENARIOS = ("auto", "normal", "down", "up", "stock", "missing", "invalid", "temporary")


class SourceError(Exception):
    pass


class SourceFormatError(SourceError):
    pass


class HtmlAdapter:
    def __init__(self, session=None, sleep=time.sleep, demo_scenario=None):
        if demo_scenario is not None and demo_scenario not in DEMO_SCENARIOS:
            raise ValueError("Неизвестный демонстрационный сценарий")
        self.session = session or requests.Session()
        self.sleep = sleep
        self.demo_scenario = demo_scenario
        self._last_request = {}

    def close(self):
        self.session.close()

    def fetch(self, offer):
        url = urljoin(offer["base_url"], offer["locator"])
        parsed = urlsplit(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise SourceError("Требуется HTTP-адрес источника")
        # Пауза применяется между запросами к одному источнику, включая повторы.
        key = offer["source_id"]
        for attempt in range(offer["retries"] + 1):
            last = self._last_request.get(key)
            if last is not None:
                remaining = offer["delay"] - (time.monotonic() - last)
                if remaining > 0:
                    self.sleep(remaining)
            self._last_request[key] = time.monotonic()
            try:
                options = {"timeout": offer["timeout"]}
                if self.demo_scenario and offer.get("type") == "demo":
                    options["params"] = {"scenario": self.demo_scenario}
                response = self.session.get(url, **options)
            except (requests.Timeout, requests.ConnectionError):
                if attempt < offer["retries"]:
                    self.sleep(min(2 ** attempt, 8))
                    continue
                raise SourceError("Источник недоступен после повторных попыток") from None
            except requests.RequestException:
                raise SourceError("Не удалось получить страницу") from None
            if response.status_code == 429:
                raise SourceError("Источник ограничил частоту запросов")
            if 500 <= response.status_code < 600 and attempt < offer["retries"]:
                self.sleep(min(2 ** attempt, 8))
                continue
            if not 200 <= response.status_code < 300:
                raise SourceError(f"Источник вернул HTTP {response.status_code}")
            return response.content
        raise SourceError("Исчерпаны попытки запроса")

    def extract(self, offer):
        html = self.fetch(offer)
        if offer["adapter"] == "books":
            products = parse_products(html, offer["locator"])
            if len(products) != 1:
                raise SourceFormatError("Ожидалась одна карточка товара")
            item = products[0]
            return {"name": item["product_name"], "price": item["price"],
                    "stock": item["availability"], "currency": offer["default_currency"]}
        if offer["adapter"] != "html":
            raise SourceFormatError("Адаптер требует настройки")
        try:
            selectors = json.loads(offer["extraction_json"])
            soup = BeautifulSoup(html, "html.parser")
            def field(name):
                selector = selectors.get(name)
                element = soup.select_one(selector) if selector else None
                return element.get_text(" ", strip=True) if element else None
            result = {name: field(name) for name in ("name", "price", "stock", "currency")}
        except (ValueError, TypeError, AttributeError, NotImplementedError, SelectorSyntaxError):
            raise SourceFormatError("Некорректные параметры извлечения") from None
        if not result["name"]:
            raise SourceFormatError("Название товара не найдено в HTML")
        result["currency"] = result["currency"] or offer["default_currency"]
        return result


def check_connection(adapter, offer):
    if offer.get("adapter") not in {"html", "books"} or (
        offer.get("adapter") == "html" and offer.get("extraction_json", "{}") == "{}"
    ):
        return "требуется настройка", "Укажите адаптер и параметры извлечения"
    try:
        from src.validation import normalize_price
        item = adapter.extract(offer)
        normalize_price(item["price"], item["currency"])
        return "доступен", "Формат данных проверен"
    except SourceFormatError as exc:
        return "неверный формат", str(exc)
    except SourceError as exc:
        return "недоступен", str(exc)
    except ValueError as exc:
        return "неверный формат", str(exc)
