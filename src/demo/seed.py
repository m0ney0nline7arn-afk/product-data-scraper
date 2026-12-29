"""Воспроизводимая демонстрационная база в отдельном файле."""

from datetime import datetime, timedelta, timezone
from contextlib import closing
from decimal import Decimal
import json
import os
from pathlib import Path
import random
import sqlite3
import tempfile

from src.services.collection import insert_observation
from src.settings import Settings
from src.storage import Database
from src.validation import normalize_time

CATEGORIES = ("Ноутбуки", "Мониторы", "Телефоны", "Планшеты", "Наушники",
              "Клавиатуры", "Мыши", "Накопители")
SOURCES = ("Север Электроника", "Техно Поставка", "Вектор Маркет")
DEFAULT_DEMO = Path("data/demo.sqlite3")
DEFAULT_URL = "http://127.0.0.1:8765"


def require_demo(path):
    path = Path(path).resolve()
    if not path.is_file():
        raise ValueError("Демонстрационная база не найдена")
    try:
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as conn:
            row = conn.execute("SELECT value FROM app_metadata WHERE key='data_mode'").fetchone()
            if not row or row[0] != "demo":
                raise ValueError("Файл не является демонстрационной базой")
    except sqlite3.DatabaseError as exc:
        raise ValueError("Файл не является демонстрационной базой") from exc
    return path


def create_demo(path=DEFAULT_DEMO, *, reset=False, confirmed=False, real_path=None,
                seed=42, anchor=None, base_url=DEFAULT_URL):
    path = Path(path).resolve()
    real_path = Path(real_path or Settings.from_env().database).resolve()
    if path == real_path:
        raise ValueError("Демонстрационная и рабочая базы должны быть разными файлами")
    if reset and not confirmed:
        raise ValueError("Для сброса требуется подтверждение")
    if path.exists():
        require_demo(path)
        if not reset:
            return path
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix="demo-build-", suffix=".sqlite3", dir=path.parent)
    os.close(fd)
    temp_path = Path(temporary)
    try:
        db = Database(temp_path)
        _populate(db, seed, anchor or datetime.now(timezone.utc) - timedelta(hours=1), base_url)
        # Готовая база заменяет только ранее проверенную демобазу.
        if path.exists():
            require_demo(path)
        os.replace(temp_path, path)
    finally:
        temp_path.unlink(missing_ok=True)
    return path


def _populate(db, seed, anchor, base_url):
    anchor = datetime.fromisoformat(normalize_time(anchor))
    rng = random.Random(seed)
    brands = ("Атлас", "Орбита", "Пульс", "Горизонт", "Спектр")
    with db.connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("UPDATE app_metadata SET value='demo' WHERE key='data_mode'")
        conn.execute("INSERT INTO app_metadata VALUES('seed',?)", (str(seed),))
        conn.execute("INSERT INTO app_metadata VALUES('anchor',?)", (normalize_time(anchor),))
        sources = [
            conn.execute(
                "INSERT INTO sources(name,type,base_url,adapter,currency,delay,timeout,retries) VALUES(?,'demo',?,'html','UZS',0,5,2)",
                (name, base_url.rstrip("/")),
            ).lastrowid for name in SOURCES
        ]
        offers = []
        for i in range(150):
            category = CATEGORIES[i % len(CATEGORIES)]
            brand = brands[i % len(brands)]
            sku = f"DEMO-{i + 1:03d}"
            name = f"{category} {brand} {100 + i}"
            created = normalize_time(anchor - timedelta(days=30))
            product = conn.execute(
                "INSERT INTO products(sku,name,brand,category,unit,created_at,updated_at) VALUES(?,?,?,?,'шт.',?,?)",
                (sku, name, brand, category, created, created),
            ).lastrowid
            base = rng.randint(80, 900) * 1000000
            for j, source in enumerate(sources):
                locator = f"/offers/{j + 1}/{i + 1}"
                offer = conn.execute(
                    "INSERT INTO offers(product_id,source_id,locator,external_sku,extraction_json) VALUES(?,?,?,?,?)",
                    (product, source, locator, sku, json.dumps(
                        {"name": "h1", "price": ".price", "currency": ".currency", "stock": ".stock"})),
                ).lastrowid
                offers.append((offer, i, j, base + j * 2300000, name))
        last = {}
        for day in range(30):
            when = normalize_time(anchor - timedelta(days=29 - day))
            eligible = [o for o in offers if not (o[1] % 29 == 0 and day >= 25)]
            bad = {o[0] for o in eligible if day in (8, 17, 24) and o[1] % 47 == 0 and o[2] == 1}
            run = conn.execute(
                "INSERT INTO collection_runs(started_at,finished_at,source_ids,planned,succeeded,failed,status) "
                "VALUES(?,?,?,?,?,?,?)",
                (when, when, json.dumps(sources), len(eligible), len(eligible) - len(bad), len(bad),
                 "partial" if bad else "success"),
            ).lastrowid
            for offer, i, j, base, name in eligible:
                if offer in bad:
                    reason = "Цена отсутствует"
                    conn.execute("INSERT INTO collection_errors(run_id,offer_id,reason,created_at) VALUES(?,?,?,?)",
                                 (run, offer, reason, when))
                    conn.execute("INSERT INTO rejected_records(run_id,offer_id,fields_json,reason,created_at) VALUES(?,?,?,?,?)",
                                 (run, offer, json.dumps({"name": name, "price": None}, ensure_ascii=False), reason, when))
                    continue
                price = base
                if i % 5 == 0 and day >= 15:
                    price = base * 90 // 100
                elif i % 5 == 1 and day >= 21:
                    price = base * 107 // 100
                elif i % 5 == 2:
                    price = base + (day // 7) * 100000
                stock = "Нет в наличии" if i % 11 == 0 and day >= 20 else "В наличии"
                insert_observation(conn, offer, run, dict(name=name, price=Decimal(price) / 100,
                                   currency="UZS", stock=stock), when)
                last[offer] = (price, "out_of_stock" if stock == "Нет в наличии" else "in_stock")
        for day in (5, 14, 23):
            when = normalize_time(anchor - timedelta(days=29 - day, minutes=-1))
            run = conn.execute(
                "INSERT INTO collection_runs(started_at,finished_at,source_ids,planned,failed,status) VALUES(?,?,?,?,?,'error')",
                (when, when, json.dumps([sources[2]]), 1, 1),
            ).lastrowid
            offer = next(o[0] for o in offers if o[1] == day and o[2] == 2)
            conn.execute("INSERT INTO collection_errors(run_id,offer_id,reason,created_at) VALUES(?,?,?,?)",
                         (run, offer, "Источник временно недоступен", when))
        conn.executemany("INSERT INTO demo_feed(offer_id,price_minor,stock) VALUES(?,?,?)",
                         [(offer, price, stock) for offer, (price, stock) in last.items()])
