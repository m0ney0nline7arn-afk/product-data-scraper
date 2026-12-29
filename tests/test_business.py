from datetime import datetime, timezone
from decimal import Decimal
from io import BytesIO
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from unittest.mock import Mock
import sqlite3

import pandas as pd
import pytest

from src.adapters import HtmlAdapter, SourceError, check_connection
from src.services import collect, compare_offers
from src.services.catalog import import_catalog
from src.services.changes import detect_changes
from src.services.collection import save_observation
from src.storage import Database, Repository
from src.validation import normalize_price, normalize_stock, normalize_time


@pytest.fixture
def catalog(tmp_path):
    repo = Repository(Database(tmp_path / "catalog.sqlite3"))
    product = repo.save_product("SKU-1", "Ноутбук", category="Техника")
    source = repo.save_source("Поставщик", "html", "html", "UZS", delay=0)
    offer = repo.save_offer(product, source, "http://localhost/item",
                            extraction={"name": "h1", "price": ".price", "stock": ".stock"})
    return repo, product, source, offer


def raw(price="1 000 000", stock="В наличии", currency="UZS"):
    return dict(name="Ноутбук", price=price, stock=stock, currency=currency)


@pytest.mark.parametrize("value,code,expected", [
    ("1 000 000 сум", "UZS", (100000000, "UZS")),
    ("£25.99", None, (2599, "GBP")),
    ("1.234,56", "EUR", (123456, "EUR")),
    ("1,234.56", "USD", (123456, "USD")),
    ("12,5", "RUB", (1250, "RUB")),
    (Decimal("0.10"), "USD", (10, "USD")),
])
def test_prices(value, code, expected):
    assert normalize_price(value, code) == expected


@pytest.mark.parametrize("price,code", [(None, "USD"), ("", "USD"), ("12", None),
                                       ("£12", "USD"), ("-2", "USD"), ("abc", "USD")])
def test_invalid_prices(price, code):
    with pytest.raises(ValueError):
        normalize_price(price, code)


def test_stock_and_time():
    assert normalize_stock("Нет в наличии") == "out_of_stock"
    assert normalize_stock(None) == "unknown"
    assert normalize_time("2025-01-01T03:00:00+03:00").startswith("2025-01-01T00:00:00")
    with pytest.raises(ValueError):
        normalize_time("2025-01-01T00:00:00")


def test_collection_history_events_and_restart(catalog):
    repo, product, source, offer = catalog
    adapter = Mock()
    adapter.extract.side_effect = [raw(), raw("900 000", "Нет в наличии"), raw("900 000", "Нет в наличии")]
    first = collect(repo, adapter=adapter)
    assert not repo.events()
    second = collect(repo, adapter=adapter)
    collect(repo, adapter=adapter)
    assert len(repo.history(product)) == 3
    assert {e["kind"] for e in repo.events()} == {"price_down", "significant", "stock_out"}
    event = next(e for e in repo.events() if e["kind"] == "price_down")
    assert event["difference_minor"] == -10000000
    assert Decimal(event["percent"]) == -10
    assert repo.runs()[0]["status"] == "success"
    assert repo.sources()[0]["last_success_at"]
    reopened = Repository(Database(repo.db.path))
    assert len(reopened.history(product)) == 3
    assert save_observation(reopened, offer, first, raw()) == reopened.history(product)[-1]["id"]
    assert len(reopened.history(product)) == 3
    assert second != first


def test_partial_failure_preserves_success(catalog):
    repo, product, source, offer = catalog
    other = repo.save_offer(product, source, "http://localhost/other")
    adapter = Mock()
    adapter.extract.side_effect = [raw(), SourceError("Источник недоступен")]
    run = collect(repo, adapter=adapter)
    assert repo.runs()[0]["status"] == "partial"
    assert repo.runs()[0]["succeeded"] == 1
    assert repo.errors(run)[0]["offer_id"] == other
    assert len(repo.history()) == 1
    adapter.extract.side_effect = ValueError("Цена отсутствует")
    collect(repo, adapter=adapter)
    assert len(repo.history()) == 1
    assert repo.runs()[0]["status"] == "error"


def test_rejected_records_are_separate(catalog):
    repo, *_ = catalog
    run = collect(repo, adapter=Mock(extract=Mock(return_value=raw(None))))
    assert not repo.history()
    assert len(repo.rejected(run)) == 1
    assert repo.runs()[0]["status"] == "error"


def test_cancelled_run(catalog):
    repo, *_ = catalog
    collect(repo, cancelled=lambda: True)
    assert repo.runs()[0]["status"] == "cancelled"
    assert repo.runs()[0]["skipped"] == 1


def test_currencies_and_comparison(catalog):
    repo, product, source, offer = catalog
    source2 = repo.save_source("Другой", "html", "html", "USD", delay=0)
    offer2 = repo.save_offer(product, source2, "http://localhost/2")
    adapter = Mock()
    adapter.extract.side_effect = [raw("100"), raw("10", currency="USD")]
    collect(repo, adapter=adapter)
    rows = compare_offers(repo, product, offer, now=datetime.now(timezone.utc))
    assert all(r["minimum"] for r in rows)
    assert rows[0]["base_delta_minor"] == 0
    assert rows[1]["base_delta_minor"] is None
    assert not detect_changes(dict(price_minor=100, currency="USD", stock="unknown"),
                              dict(price_minor=200, currency="UZS", stock="unknown"))
    assert not detect_changes(dict(price_minor=0, currency="USD", stock="unknown"),
                              dict(price_minor=0, currency="USD", stock="unknown"))
    events = detect_changes(dict(price_minor=0, currency="USD", stock="out_of_stock"),
                            dict(price_minor=100, currency="USD", stock="in_stock"))
    assert events[0]["percent"] is None
    assert events[1]["kind"] == "stock_in"


def test_html_and_connection(catalog):
    repo, *_ = catalog
    session = Mock()
    session.get.return_value = Mock(status_code=200, content=b'<h1>Item</h1><b class="price">12</b><i class="stock">In stock</i>')
    adapter = HtmlAdapter(session=session, sleep=lambda _: None)
    offer = repo.offers()[0]
    assert adapter.extract(offer)["price"] == "12"
    assert check_connection(adapter, offer)[0] == "доступен"
    session.get.return_value = Mock(status_code=503)
    with pytest.raises(SourceError):
        adapter.extract(offer)
    assert session.get.call_count == 5


def test_import_and_conflicts(catalog):
    repo, *_ = catalog
    result = import_catalog(repo, "sku,name,category\nSKU-1,Дубль,Техника\nSKU-2,Мышь,Техника\n".encode(), "csv")
    assert result["created"] == 1
    assert result["errors"][0]["reason"] == "Конфликт SKU"
    stream = BytesIO()
    pd.DataFrame([{"sku": "SKU-3", "name": "Клавиатура"}]).to_excel(stream, index=False)
    assert import_catalog(repo, stream.getvalue(), "xlsx")["created"] == 1
    with pytest.raises(ValueError):
        import_catalog(repo, b"", "csv")
    assert len(repo.products(category="Техника")) == 2
    assert len(repo.products(search="SKU-3")) == 1


def test_offer_identity_and_foreign_keys(catalog):
    repo, product, source, offer = catalog
    collect(repo, adapter=Mock(extract=Mock(return_value=raw())))
    with pytest.raises(ValueError):
        repo.save_offer(product, source, "http://localhost/new", offer_id=offer)
    with pytest.raises(sqlite3.IntegrityError):
        repo.save_offer(9999, source, "http://localhost/missing")


def test_collection_over_local_http(tmp_path):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = '<h1>Товар</h1><b class="price">125,50</b><i class="stock">В наличии</i>'.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        repo = Repository(Database(tmp_path / "http.sqlite3"))
        product = repo.save_product("HTTP-1", "Товар")
        source = repo.save_source("Локальный", "html", "html", "UZS",
                                  base_url=f"http://127.0.0.1:{server.server_port}", delay=0)
        repo.save_offer(product, source, "/item",
                        extraction={"name": "h1", "price": ".price", "stock": ".stock"})
        collect(repo)
        assert repo.runs()[0]["status"] == "success"
        assert repo.history()[0]["price_minor"] == 12550
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
