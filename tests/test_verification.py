import subprocess
import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src.services.catalog import import_catalog
from src.services.collection import save_observation
from src.services import collect
from src.storage import Database, Repository
from unittest.mock import Mock


def test_import_formats_and_restart(tmp_path):
    path = tmp_path / "real.sqlite3"
    repo = Repository(Database(path))
    result = import_catalog(repo, "sku;name;category\nA-01;Товар;Техника\n".encode(), "csv")
    assert result["created"] == 1
    with pytest.raises(ValueError):
        import_catalog(repo, b"not an excel file", "xlsx")
    source = repo.save_source("Источник", "html", "html", "USD")
    offer = repo.save_offer(repo.products()[0]["id"], source, "http://localhost/item")
    run = collect(repo, adapter=Mock(extract=Mock(return_value={
        "name": "Товар", "price": "12.50", "currency": "USD", "stock": "В наличии"})))
    code = """
import sys
from src.storage import Database, Repository
repo = Repository(Database(sys.argv[1]))
assert repo.history()[0]['price_minor'] == 1250
assert repo.runs()[0]['status'] == 'success'
"""
    subprocess.run([sys.executable, "-c", code, str(path)], check=True)


def test_report_filters_in_ui(tmp_path, monkeypatch):
    monkeypatch.setenv("PDS_DEMO_DATABASE", str(tmp_path / "demo.sqlite3"))
    monkeypatch.setenv("PDS_DATABASE", str(tmp_path / "real.sqlite3"))
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
    app.sidebar.radio[1].set_value("Отчёты").run()
    app.selectbox(key="report_kind").set_value("История цен").run()
    app.multiselect(key="report_sources").set_value([1]).run()
    assert not app.exception
    frame = app.dataframe[0].value
    assert len(frame) > 0
    assert frame["Источник"].nunique() == 1
