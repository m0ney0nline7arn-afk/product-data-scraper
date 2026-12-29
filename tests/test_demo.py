from datetime import datetime, timezone
from decimal import Decimal
import shutil
import sqlite3

import pytest

from src.adapters import HtmlAdapter, SourceError
from src.demo.seed import create_demo, require_demo
from src.demo.server import demo_server
from src.services import collect
from src.settings import Settings
from src.storage import Database, Repository
from src.storage.modes import open_mode_database

ANCHOR = datetime(2026, 1, 30, 12, tzinfo=timezone.utc)


@pytest.fixture(scope="module")
def seed_file(tmp_path_factory):
    root = tmp_path_factory.mktemp("seed")
    return create_demo(root / "demo.sqlite3", real_path=root / "real.sqlite3", anchor=ANCHOR)


@pytest.fixture
def demo_file(seed_file, tmp_path):
    path = tmp_path / "demo.sqlite3"
    shutil.copy2(seed_file, path)
    return path


def test_seed_consistency(seed_file):
    repo = Repository(Database(seed_file))
    assert len(repo.products()) == 150
    assert len({p["category"] for p in repo.products()}) == 8
    assert len(repo.sources()) == 3
    assert len(repo.offers()) == 450
    assert len({r["observed_at"][:10] for r in repo.history()}) == 30
    assert {"price_up", "price_down", "stock_out", "significant"} <= {e["kind"] for e in repo.events()}
    assert len([r for r in repo.runs() if r["status"] == "error"]) == 3
    assert repo.rows("SELECT COUNT(*) AS n FROM rejected_records")[0]["n"] > 0
    assert repo.rows("SELECT COUNT(*) AS n FROM demo_feed")[0]["n"] == 450
    for event in repo.events():
        if event["kind"] == "price_down":
            previous = repo.rows("SELECT price_minor FROM observations WHERE id=?", (event["previous_id"],))[0]
            current = repo.rows("SELECT price_minor FROM observations WHERE id=?", (event["observation_id"],))[0]
            assert str(previous["price_minor"]) == event["old_value"]
            assert str(current["price_minor"]) == event["new_value"]
            break


def test_repeatable_seed(demo_file, tmp_path):
    other = create_demo(tmp_path / "other.sqlite3", real_path=tmp_path / "real.sqlite3", anchor=ANCHOR)
    first, second = Repository(Database(demo_file)), Repository(Database(other))
    assert first.history() == second.history()
    assert first.events() == second.events()


def test_http_scenarios_and_repeat_collection(demo_file):
    repo = Repository(Database(demo_file))
    adapter = HtmlAdapter(sleep=lambda _: None)
    try:
        with demo_server(demo_file) as base:
            with repo.db.connect() as conn:
                conn.execute("UPDATE sources SET base_url=?", (base,))
            offer = repo.offers()[0]
            def extract(scenario):
                return adapter.extract({**offer, "locator": offer["locator"] + "?scenario=" + scenario})
            normal = extract("normal")
            assert Decimal(extract("down")["price"]) < Decimal(normal["price"])
            assert Decimal(extract("up")["price"]) > Decimal(normal["price"]) * Decimal("0.9")
            assert extract("stock")["stock"] != normal["stock"]
            assert extract("missing")["price"] is None
            with pytest.raises(SourceError):
                extract("invalid")
            assert extract("temporary")["name"]
            before = len(repo.history(product_id=1))
            collect(repo, product_ids=[1])
            collect(repo, product_ids=[1])
            assert len(repo.history(product_id=1)) == before + 6
            assert repo.runs()[0]["status"] == "success"
            missing = HtmlAdapter(demo_scenario="missing")
            try:
                run = collect(repo, product_ids=[1], adapter=missing)
            finally:
                missing.close()
            assert repo.runs()[0]["status"] == "error"
            assert len(repo.rejected(run)) == 3
    finally:
        adapter.close()


def test_reset_and_mode_isolation(demo_file, tmp_path):
    real = tmp_path / "real.sqlite3"
    settings = Settings(database=real, demo_database=demo_file)
    real_db = open_mode_database(settings, "real")
    Repository(real_db).save_product("REAL-1", "Реальный товар")
    assert require_demo(open_mode_database(settings, "demo").path) == demo_file.resolve()
    with pytest.raises(ValueError):
        create_demo(demo_file, reset=True, real_path=real)
    with pytest.raises(ValueError):
        create_demo(real, reset=True, confirmed=True, real_path=tmp_path / "another.sqlite3")
    with pytest.raises(ValueError):
        open_mode_database(Settings(database=demo_file, demo_database=real), "real")
    create_demo(demo_file, reset=True, confirmed=True, real_path=real, anchor=ANCHOR)
    assert len(Repository(real_db).products()) == 1
    assert len(Repository(Database(demo_file)).products()) == 150
