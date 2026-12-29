"""Точка входа интерфейса."""

from types import SimpleNamespace
from pathlib import Path
import streamlit as st

from src.demo.seed import create_demo
from src.settings import Settings
from ui.common import get_repo, query, select
from ui import overview, catalog, sources, collection, analytics, reports, preferences

st.set_page_config(page_title="Мониторинг цен", page_icon="📊", layout="wide")
settings = Settings.from_env()
mode = st.sidebar.radio("Режим данных", ["demo", "real"],
                        format_func=lambda x: "Демонстрация" if x == "demo" else "Реальные данные")
if mode == "demo":
    try:
        create_demo(settings.demo_database, real_path=settings.database)
    except (ValueError, OSError) as exc:
        st.error(str(exc))
        st.stop()
try:
    ctx = SimpleNamespace(settings=settings, mode=mode, repo=get_repo(settings, mode))
except (ValueError, OSError) as exc:
    st.error(str(exc))
    st.stop()

prefs = query(ctx, "preferences")
if settings.logo_path and Path(settings.logo_path).is_file():
    st.sidebar.image(settings.logo_path, width=140, alt="Логотип приложения")
st.sidebar.title(prefs["app_name"])
pages = {
    "Обзор": overview.render, "Товары": catalog.render, "Источники": sources.render,
    "Сбор данных": collection.render, "Сравнение цен": analytics.comparison,
    "История цен": analytics.history, "Изменения": analytics.changes,
    "Журнал запусков": collection.runs, "Отчёты": reports.render, "Настройки": preferences.render,
}
page = st.sidebar.radio("Раздел", list(pages), key="navigation")
st.title(prefs["app_name"])
st.caption("Режим · " + ("Демонстрация" if mode == "demo" else "Реальные данные"))
if notice := st.session_state.pop("_notice", None):
    st.success(notice)
st.header(page)
pages[page](ctx, prefs)
