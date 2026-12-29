import streamlit as st

from src.demo.seed import create_demo
from src.services.preferences import save_preferences
from src.validation import CURRENCIES
from .common import action, changed, demo_runtime


def render(ctx, prefs):
    with st.form("preferences"):
        name = st.text_input("Название приложения", prefs["app_name"])
        currencies = sorted(CURRENCIES)
        currency = st.selectbox("Валюта по умолчанию", currencies, index=currencies.index(prefs["currency"]))
        threshold = st.number_input("Порог существенного изменения, %", min_value=0.0,
                                    value=float(prefs["change_threshold"]))
        stale = st.number_input("Срок устаревания, часов", min_value=0, value=int(prefs["stale_hours"]))
        timeout = st.number_input("Тайм-аут новых источников, с", min_value=0.1, value=float(prefs["timeout"]))
        retries = st.number_input("Повторы новых источников", min_value=0, max_value=5, value=int(prefs["retries"]))
        delay = st.number_input("Задержка новых источников, с", min_value=0.0, value=float(prefs["delay"]))
        title = st.text_input("Название отчёта", prefs["report_title"])
        delimiter = st.selectbox("Разделитель CSV", [";", ","],
                                 index=[";", ","].index(prefs["csv_delimiter"]))
        if st.form_submit_button("Сохранить настройки"):
            action(lambda: save_preferences(ctx.repo, dict(app_name=name, currency=currency,
                change_threshold=str(threshold), stale_hours=stale, timeout=timeout,
                retries=retries, delay=delay, report_title=title, csv_delimiter=delimiter)))
    if ctx.mode == "demo":
        st.subheader("Демонстрационные данные")
        confirm = st.checkbox("Подтверждаю сброс демонстрационных данных")
        if st.button("Сбросить демонстрацию", disabled=not confirm):
            runtime = demo_runtime(str(ctx.repo.db.path.resolve()))
            runtime.stop()
            demo_runtime.clear()
            action(lambda: create_demo(ctx.settings.demo_database, reset=True, confirmed=True,
                                       real_path=ctx.settings.database), "Демонстрация восстановлена")
    else:
        st.info("Загрузка демонстрационных данных доступна в режиме «Демонстрация».")
