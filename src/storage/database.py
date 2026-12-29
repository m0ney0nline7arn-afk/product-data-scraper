"""Версионирование локальной базы SQLite."""

from contextlib import contextmanager
from pathlib import Path
import sqlite3

MIGRATIONS = [
    """
    CREATE TABLE products (
        id INTEGER PRIMARY KEY, sku TEXT NOT NULL UNIQUE COLLATE NOCASE,
        name TEXT NOT NULL, brand TEXT NOT NULL DEFAULT '', category TEXT NOT NULL DEFAULT '',
        unit TEXT NOT NULL DEFAULT 'шт.', active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
        created_at TEXT NOT NULL, updated_at TEXT NOT NULL
    );
    CREATE TABLE sources (
        id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, type TEXT NOT NULL,
        base_url TEXT NOT NULL DEFAULT '', adapter TEXT NOT NULL,
        currency TEXT NOT NULL, delay REAL NOT NULL DEFAULT 1 CHECK(delay >= 0),
        timeout REAL NOT NULL DEFAULT 15 CHECK(timeout > 0),
        retries INTEGER NOT NULL DEFAULT 2 CHECK(retries BETWEEN 0 AND 5),
        active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)), last_success_at TEXT
    );
    CREATE TABLE offers (
        id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL REFERENCES products(id),
        source_id INTEGER NOT NULL REFERENCES sources(id), locator TEXT NOT NULL,
        external_sku TEXT NOT NULL DEFAULT '', active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
        extraction_json TEXT NOT NULL DEFAULT '{}',
        UNIQUE(product_id, source_id, locator)
    );
    CREATE TABLE collection_runs (
        id INTEGER PRIMARY KEY, started_at TEXT NOT NULL, finished_at TEXT,
        source_ids TEXT NOT NULL, planned INTEGER NOT NULL, succeeded INTEGER NOT NULL DEFAULT 0,
        skipped INTEGER NOT NULL DEFAULT 0, failed INTEGER NOT NULL DEFAULT 0,
        status TEXT NOT NULL CHECK(status IN ('running','success','partial','error','cancelled'))
    );
    CREATE TABLE observations (
        id INTEGER PRIMARY KEY, offer_id INTEGER NOT NULL REFERENCES offers(id),
        run_id INTEGER NOT NULL REFERENCES collection_runs(id), price_minor INTEGER NOT NULL CHECK(price_minor >= 0),
        currency TEXT NOT NULL, stock TEXT NOT NULL CHECK(stock IN ('in_stock','out_of_stock','unknown')),
        observed_at TEXT NOT NULL, validation_status TEXT NOT NULL DEFAULT 'valid',
        UNIQUE(offer_id, run_id)
    );
    CREATE TABLE collection_errors (
        id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES collection_runs(id),
        offer_id INTEGER REFERENCES offers(id), reason TEXT NOT NULL, created_at TEXT NOT NULL
    );
    CREATE TABLE change_events (
        id INTEGER PRIMARY KEY, observation_id INTEGER NOT NULL REFERENCES observations(id),
        previous_id INTEGER NOT NULL REFERENCES observations(id), kind TEXT NOT NULL,
        old_value TEXT NOT NULL, new_value TEXT NOT NULL, difference_minor INTEGER,
        percent TEXT, created_at TEXT NOT NULL, UNIQUE(observation_id, kind)
    );
    CREATE INDEX idx_observations_offer_time ON observations(offer_id, observed_at DESC, id DESC);
    CREATE INDEX idx_offers_source ON offers(source_id, active);
    CREATE INDEX idx_events_time ON change_events(created_at DESC);
    CREATE INDEX idx_errors_run ON collection_errors(run_id);
    """,
    """
    CREATE TABLE rejected_records (
        id INTEGER PRIMARY KEY, run_id INTEGER NOT NULL REFERENCES collection_runs(id),
        offer_id INTEGER NOT NULL REFERENCES offers(id), fields_json TEXT NOT NULL,
        reason TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(run_id, offer_id)
    );
    """,
    """
    CREATE TABLE app_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    INSERT INTO app_metadata(key,value) VALUES ('data_mode','real');
    CREATE TABLE demo_feed (
        offer_id INTEGER PRIMARY KEY REFERENCES offers(id),
        price_minor INTEGER NOT NULL, stock TEXT NOT NULL, step INTEGER NOT NULL DEFAULT 0
    );
    """,
]


class Database:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version > len(MIGRATIONS):
                raise ValueError("Версия базы новее поддерживаемой")
            for index in range(version, len(MIGRATIONS)):
                connection.executescript(
                    f"BEGIN IMMEDIATE;\n{MIGRATIONS[index]}\nPRAGMA user_version={index + 1};\nCOMMIT;"
                )

    @contextmanager
    def connect(self):
        connection = sqlite3.connect(self.path, timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()
