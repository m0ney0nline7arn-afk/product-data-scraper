"""Операции каталога и запросы для аналитики."""

import json
from src.validation import CURRENCIES, utc_now
from .database import Database


class Repository:
    def __init__(self, db: Database):
        self.db = db

    def rows(self, sql, params=()):
        with self.db.connect() as conn:
            return [dict(row) for row in conn.execute(sql, params)]

    def save_product(self, sku, name, brand="", category="", unit="шт.", active=True, product_id=None):
        sku, name = sku.strip(), name.strip()
        if not sku or not name:
            raise ValueError("Артикул и название обязательны")
        now = utc_now()
        values = (sku, name, brand.strip(), category.strip(), unit.strip(), int(active), now)
        with self.db.connect() as conn:
            if product_id is None:
                return conn.execute(
                    "INSERT INTO products(sku,name,brand,category,unit,active,updated_at,created_at) VALUES(?,?,?,?,?,?,?,?)",
                    (*values, now),
                ).lastrowid
            cursor = conn.execute(
                "UPDATE products SET sku=?,name=?,brand=?,category=?,unit=?,active=?,updated_at=? WHERE id=?",
                (*values, product_id),
            )
            if not cursor.rowcount:
                raise ValueError("Товар не найден")
            return product_id

    def products(self, search="", category=None, active=None):
        clauses, params = [], []
        if search:
            clauses.append("(p.name LIKE ? OR p.sku LIKE ?)")
            params.extend([f"%{search}%"] * 2)
        if category is not None:
            clauses.append("p.category=?")
            params.append(category)
        if active is not None:
            clauses.append("p.active=?")
            params.append(int(active))
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        return self.rows(
            "SELECT p.*, (SELECT COUNT(DISTINCT source_id) FROM offers WHERE product_id=p.id AND active=1) "
            "AS source_count, (SELECT MAX(observed_at) FROM observations o JOIN offers f ON f.id=o.offer_id "
            "WHERE f.product_id=p.id) AS last_observed_at FROM products p" + where + " ORDER BY p.id", params
        )

    def save_source(self, name, type, adapter, currency, base_url="", delay=1, timeout=15,
                    retries=2, active=True, source_id=None):
        currency = currency.upper().strip()
        if not name.strip() or currency not in CURRENCIES or delay < 0 or timeout <= 0 or not 0 <= retries <= 5:
            raise ValueError("Некорректные настройки источника")
        values = (name.strip(), type, base_url, adapter, currency, delay, timeout, retries, int(active))
        with self.db.connect() as conn:
            if source_id is None:
                return conn.execute(
                    "INSERT INTO sources(name,type,base_url,adapter,currency,delay,timeout,retries,active) "
                    "VALUES(?,?,?,?,?,?,?,?,?)", values
                ).lastrowid
            cursor = conn.execute(
                "UPDATE sources SET name=?,type=?,base_url=?,adapter=?,currency=?,delay=?,timeout=?,retries=?,active=? WHERE id=?",
                (*values, source_id),
            )
            if not cursor.rowcount:
                raise ValueError("Источник не найден")
            return source_id

    def sources(self):
        return self.rows("SELECT * FROM sources ORDER BY id")

    def save_offer(self, product_id, source_id, locator, external_sku="", active=True,
                   extraction=None, offer_id=None):
        if not locator.strip() or not isinstance(extraction or {}, dict):
            raise ValueError("Укажите адрес или внешний ID")
        values = (product_id, source_id, locator.strip(), external_sku, int(active),
                  json.dumps(extraction or {}, ensure_ascii=False))
        with self.db.connect() as conn:
            if offer_id is None:
                return conn.execute(
                    "INSERT INTO offers(product_id,source_id,locator,external_sku,active,extraction_json) VALUES(?,?,?,?,?,?)",
                    values,
                ).lastrowid
            old = conn.execute("SELECT product_id,source_id,locator FROM offers WHERE id=?", (offer_id,)).fetchone()
            if old and tuple(old) != (product_id, source_id, locator.strip()):
                if conn.execute("SELECT 1 FROM observations WHERE offer_id=? LIMIT 1", (offer_id,)).fetchone():
                    raise ValueError("Для привязки с историей создайте новую запись")
            cursor = conn.execute(
                "UPDATE offers SET product_id=?,source_id=?,locator=?,external_sku=?,active=?,extraction_json=? WHERE id=?",
                (*values, offer_id),
            )
            if not cursor.rowcount:
                raise ValueError("Привязка не найдена")
            return offer_id

    def offers(self, product_id=None, source_id=None, active_only=False):
        clauses, params = [], []
        for column, value in (("f.product_id", product_id), ("f.source_id", source_id)):
            if value is not None:
                clauses.append(column + "=?")
                params.append(value)
        if active_only:
            clauses.append("f.active=1 AND p.active=1 AND s.active=1")
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        return self.rows(
            "SELECT f.*,p.sku,p.name AS product_name,p.category,s.name AS source_name,s.adapter,s.type,"
            "s.base_url,s.currency AS default_currency,s.delay,s.timeout,s.retries "
            "FROM offers f JOIN products p ON p.id=f.product_id JOIN sources s ON s.id=f.source_id" +
            where + " ORDER BY f.id", params
        )

    def history(self, product_id=None, source_id=None, start=None, end=None, run_id=None):
        clauses, params = [], []
        for column, op, value in (("f.product_id", "=", product_id), ("f.source_id", "=", source_id),
                                  ("o.observed_at", ">=", start), ("o.observed_at", "<=", end),
                                  ("o.run_id", "=", run_id)):
            if value is not None:
                clauses.append(column + op + "?")
                params.append(value)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        return self.rows(
            "SELECT o.*,f.product_id,f.source_id,p.sku,p.name AS product_name,p.category,s.name AS source_name "
            "FROM observations o JOIN offers f ON f.id=o.offer_id JOIN products p ON p.id=f.product_id "
            "JOIN sources s ON s.id=f.source_id" + where + " ORDER BY o.observed_at DESC,o.id DESC", params
        )

    def events(self, product_id=None, source_id=None, start=None, end=None, kind=None, category=None):
        clauses, params = [], []
        for column, op, value in (("f.product_id", "=", product_id), ("f.source_id", "=", source_id),
                                  ("e.created_at", ">=", start), ("e.created_at", "<=", end),
                                  ("e.kind", "=", kind), ("p.category", "=", category)):
            if value is not None:
                clauses.append(column + op + "?")
                params.append(value)
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        return self.rows(
            "SELECT e.*,o.currency,f.product_id,f.source_id,p.sku,p.name AS product_name,p.category,s.name AS source_name "
            "FROM change_events e JOIN observations o ON o.id=e.observation_id JOIN offers f ON f.id=o.offer_id "
            "JOIN products p ON p.id=f.product_id JOIN sources s ON s.id=f.source_id" +
            where + " ORDER BY e.created_at DESC,e.id DESC", params
        )

    def runs(self):
        return self.rows("SELECT * FROM collection_runs ORDER BY id DESC")

    def rejected(self, run_id):
        return self.rows("SELECT * FROM rejected_records WHERE run_id=? ORDER BY id", (run_id,))

    def errors(self, run_id=None):
        where, params = (" WHERE e.run_id=?", (run_id,)) if run_id is not None else ("", ())
        return self.rows(
            "SELECT e.*,p.sku,p.name AS product_name,p.category,f.source_id,s.name AS source_name FROM collection_errors e "
            "LEFT JOIN offers f ON f.id=e.offer_id LEFT JOIN products p ON p.id=f.product_id "
            "LEFT JOIN sources s ON s.id=f.source_id" + where + " ORDER BY e.id DESC", params
        )
