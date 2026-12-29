"""Общие элементы интерфейса и кэш чтения."""

from decimal import Decimal
from threading import Thread
import sqlite3

import pandas as pd
import streamlit as st

from src.adapters import HtmlAdapter
from src.demo.server import make_server
from src.services import compare_offers
from src.services.comparison import current_offers
from src.services.preferences import load_preferences
from src.services.reports import report_rows
from src.storage import Repository
from src.storage.modes import open_mode_database

LABELS = {
    "id": "ID", "sku": "Артикул", "name": "Название", "product_name": "Товар",
    "brand": "Бренд", "category": "Категория", "unit": "Единица", "active": "Активность",
    "source_name": "Источник", "source_count": "Источники", "type": "Тип", "adapter": "Адаптер",
    "base_url": "Адрес", "currency": "Валюта", "delay": "Задержка, с", "timeout": "Тайм-аут, с",
    "retries": "Повторы", "last_success_at": "Последний сбор", "last_observed_at": "Обновлено",
    "locator": "Адрес предложения", "external_sku": "Артикул источника", "price_minor": "Цена",
    "stock": "Наличие", "observed_at": "Проверено", "stale": "Устарело",
    "delta_minor": "Изменение цены", "base_delta_minor": "Разница с базовой", "minimum": "Минимум",
    "kind": "Тип изменения", "old_value": "Было", "new_value": "Стало",
    "difference_minor": "Разница", "percent": "Изменение, %", "created_at": "Дата",
    "started_at": "Начало", "finished_at": "Окончание", "planned": "Запланировано",
    "succeeded": "Успешно", "failed": "Ошибки", "skipped": "Пропущено", "status": "Статус",
    "reason": "Причина", "run_id": "Запуск", "validation_status": "Проверка", "duration": "Длительность, с",
    "offer_count": "Предложения",
}
VALUES = {
    "in_stock": "В наличии", "out_of_stock": "Нет в наличии", "unknown": "Неизвестно",
    "price_up": "Повышение цены", "price_down": "Снижение цены", "significant": "Существенное изменение",
    "stock_in": "Появление", "stock_out": "Исчезновение", "running": "Выполняется",
    "success": "Успешно", "partial": "Частично выполнено", "error": "Ошибка",
    "cancelled": "Отменено", "valid": "Проверено", "html": "HTML", "books": "Books",
    "demo": "Демонстрация", "real": "Реальный",
}


@st.cache_resource
def get_repo(settings, mode):
    return Repository(open_mode_database(settings, mode))


@st.cache_data(ttl=15, show_spinner=False)
def read(settings, mode, method, args=(), kwargs=()):
    repo = get_repo(settings, mode)
    options = dict(kwargs)
    if method == "compare":
        return compare_offers(repo, *args, **options)
    if method == "current":
        return current_offers(repo, *args, **options)
    if method == "preferences":
        return load_preferences(repo, settings)
    if method == "report":
        return report_rows(repo, *args, **options)
    return getattr(repo, method)(*args, **options)


def query(ctx, method, *args, **kwargs):
    return read(ctx.settings, ctx.mode, method, args, tuple(sorted(kwargs.items())))


def changed(message=None):
    read.clear()
    if message:
        st.session_state["_notice"] = message
    st.rerun()


def action(fn, message="Сохранено"):
    try:
        fn()
    except (ValueError, TypeError, sqlite3.Error, OSError) as exc:
        st.error(str(exc))
        return
    changed(message)


def select(label, options, key, format_func=str, default=0):
    saved = "_saved_" + key
    value = st.session_state.get(saved)
    index = options.index(value) if value in options else min(default, len(options) - 1)
    def remember():
        st.session_state[saved] = st.session_state[key]
    return st.selectbox(label, options, index=index, key=key, format_func=format_func, on_change=remember)


def remember_widget(key):
    st.session_state["_saved_" + key] = st.session_state[key]


def multiselect(label, options, key, format_func=str):
    saved = [x for x in st.session_state.get("_saved_" + key, []) if x in options]
    return st.multiselect(label, options, default=saved, key=key, format_func=format_func,
                          placeholder="Выберите значения",
                          on_change=remember_widget, args=(key,))


def date_input(label, default, key):
    value = st.session_state.get("_saved_" + key, default)
    return st.date_input(label, value=value, key=key, on_change=remember_widget, args=(key,))


def money(minor):
    return "" if minor is None else f"{Decimal(int(minor)) / 100:,.2f}".replace(",", " ")


def table(rows, columns=None):
    if not rows:
        st.info("Нет данных для выбранных условий.")
        return
    frame = pd.DataFrame(rows)
    if "kind" in frame and "old_value" in frame:
        for col in ("old_value", "new_value"):
            frame[col] = [money(int(value)) if kind in ("price_up", "price_down", "significant")
                          else VALUES.get(value, value)
                          for kind, value in zip(frame["kind"], frame[col])]
    columns = columns or [c for c in frame.columns if c in LABELS]
    frame = frame.reindex(columns=columns).copy()
    for col in ("price_minor", "delta_minor", "base_delta_minor", "difference_minor"):
        if col in frame:
            frame[col] = frame[col].map(lambda x: "" if pd.isna(x) else money(x))
    for col in ("stock", "kind", "status", "validation_status", "type", "adapter"):
        if col in frame:
            frame[col] = frame[col].map(lambda x: VALUES.get(x, x))
    for col in ("active", "stale", "minimum"):
        if col in frame:
            frame[col] = frame[col].map(lambda x: "Да" if x else "Нет")
    st.dataframe(frame.rename(columns=LABELS), width="stretch", hide_index=True)


def product_select(ctx, key):
    products = query(ctx, "products")
    if not products:
        st.info("Добавьте товар в каталоге.")
        return None
    names = {p["id"]: f'{p["sku"]} · {p["name"]}' for p in products}
    return select("Товар", list(names), key, names.get)


def source_select(ctx, key, all_option=True):
    sources = query(ctx, "sources")
    names = {s["id"]: s["name"] for s in sources}
    options = ([None] if all_option else []) + list(names)
    if not options:
        st.info("Добавьте источник.")
        return None
    return select("Источник", options, key, lambda x: "Все источники" if x is None else names[x])


def chart_history(rows):
    if not rows:
        st.info("История пока отсутствует.")
        return
    import plotly.express as px
    frame = pd.DataFrame(rows).sort_values("observed_at")
    # Числовое преобразование используется только для отображения графика.
    frame["Цена"] = frame["price_minor"] / 100
    fig = px.scatter(frame, x="observed_at", y="Цена", color="source_name",
                     symbol="currency", labels={"observed_at": "Дата", "source_name": "Источник",
                                                "currency": "Валюта"})
    for trace in fig.data:
        trace.update(mode="lines+markers", connectgaps=False)
    fig.update_xaxes(tickformat="%d.%m")
    st.plotly_chart(fig, width="stretch")


class DemoRuntime:
    def __init__(self, path):
        self.server = make_server(path, 0)
        self.thread = Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()


@st.cache_resource
def demo_runtime(path):
    return DemoRuntime(path)


class UiAdapter(HtmlAdapter):
    def __init__(self, ctx, scenario):
        super().__init__(demo_scenario=scenario if ctx.mode == "demo" else None)
        self.ctx = ctx

    def extract(self, offer):
        if self.ctx.mode == "demo" and offer["type"] == "demo":
            runtime = demo_runtime(str(self.ctx.repo.db.path.resolve()))
            offer = {**offer, "base_url": runtime.url}
        return super().extract(offer)
