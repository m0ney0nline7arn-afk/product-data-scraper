import streamlit as st

from src.adapters import HtmlAdapter, check_connection
from src.validation import CURRENCIES
from .common import UiAdapter, action, query, select, table


def render(ctx, prefs):
    sources = query(ctx, "sources")
    offers = query(ctx, "offers")
    table([{**s, "offer_count": sum(o["source_id"] == s["id"] for o in offers)} for s in sources],
          ["id", "name", "type", "adapter", "currency", "offer_count", "active", "last_success_at"])
    ids = {s["id"]: s for s in sources}
    selected = select("Источник для редактирования", [None, *ids], "source_edit",
                      lambda x: "Новый источник" if x is None else ids[x]["name"])
    old = ids.get(selected, {})
    with st.form("source_form"):
        name = st.text_input("Название", old.get("name", ""))
        types = ["html", "books", "demo"]
        if ctx.mode != "demo" or not old:
            types.remove("demo")
        kind = st.selectbox("Тип", types, index=types.index(old["type"]) if old.get("type") in types else 0,
                            format_func=lambda x: {"html": "HTML-сайт", "books": "Books to Scrape",
                                                   "demo": "Демонстрационный"}[x])
        adapters = ["html", "books"]
        adapter = st.selectbox("Адаптер", adapters, index=adapters.index(old.get("adapter", "html")),
                               format_func=lambda x: "HTML по правилам" if x == "html" else "Books to Scrape")
        url = st.text_input("Базовый адрес", old.get("base_url", ""))
        currency = st.selectbox("Валюта", sorted(CURRENCIES),
                                index=sorted(CURRENCIES).index(old.get("currency", prefs["currency"])))
        delay = st.number_input("Задержка, с", min_value=0.0, value=float(old.get("delay", prefs["delay"])))
        timeout = st.number_input("Тайм-аут, с", min_value=0.1, value=float(old.get("timeout", prefs["timeout"])))
        retries = st.number_input("Повторы", min_value=0, max_value=5, value=int(old.get("retries", prefs["retries"])))
        active = st.checkbox("Активен", bool(old.get("active", True)))
        if st.form_submit_button("Сохранить источник"):
            action(lambda: ctx.repo.save_source(name, kind, adapter, currency, url, delay, timeout, retries,
                                               active, selected))
    linked = [o for o in offers if o["source_id"] == selected]
    if linked:
        mapping = {o["id"]: o for o in linked}
        offer = select("Карточка для проверки", list(mapping), "check_offer",
                       lambda x: mapping[x]["product_name"])
        if st.button("Проверить подключение"):
            adapter = UiAdapter(ctx, "normal")
            try:
                status, reason = check_connection(adapter, mapping[offer])
                st.info(f"{status.capitalize()} · {reason}")
            finally:
                adapter.close()
    elif selected is not None:
        st.info("Для проверки привяжите к источнику предложение в разделе «Товары».")
