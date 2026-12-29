from pathlib import Path

from streamlit.testing.v1 import AppTest

from src.demo.seed import create_demo


def test_navigation_and_collection(tmp_path, monkeypatch):
    demo = create_demo(tmp_path / "demo.sqlite3", real_path=tmp_path / "real.sqlite3")
    monkeypatch.setenv("PDS_DEMO_DATABASE", str(demo))
    monkeypatch.setenv("PDS_DATABASE", str(tmp_path / "real.sqlite3"))
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
    assert not app.exception
    pages = ["Товары", "Источники", "Сбор данных", "Сравнение цен", "История цен",
             "Изменения", "Журнал запусков", "Отчёты", "Настройки", "Обзор"]
    for page in pages:
        app.sidebar.radio[1].set_value(page).run()
        assert not app.exception, (page, app.exception)
    app.sidebar.radio[1].set_value("Сбор данных").run()
    app.multiselect[0].set_value([1]).run()
    next(b for b in app.button if b.label == "Начать сбор").click().run()
    assert not app.exception
    app.sidebar.radio[1].set_value("Настройки").run()
    assert not app.exception
    app.sidebar.radio[1].set_value("Сбор данных").run()
    assert app.multiselect[0].value == [1]


def test_real_mode_empty_and_product_form(tmp_path, monkeypatch):
    monkeypatch.setenv("PDS_DEMO_DATABASE", str(tmp_path / "demo.sqlite3"))
    monkeypatch.setenv("PDS_DATABASE", str(tmp_path / "real.sqlite3"))
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
    app.sidebar.radio[0].set_value("real").run()
    app.sidebar.radio[1].set_value("Товары").run()
    assert not app.exception
    app.text_input[1].set_value("SKU-1")
    app.text_input[2].set_value("Тестовый товар")
    next(b for b in app.button if b.label == "Добавить").click().run()
    assert not app.exception
    assert any("Сохранено" in s.value for s in app.success)
