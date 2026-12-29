from datetime import date, datetime, time, timedelta, timezone
import streamlit as st

from .common import chart_history, date_input, product_select, query, select, source_select, table


def period(key):
    today = date.today()
    start = date_input("С даты", today - timedelta(days=29), key + "_start")
    end = date_input("По дату", today, key + "_end")
    if start > end:
        st.warning("Начало периода позже окончания.")
        st.stop()
    return (datetime.combine(start, time.min, timezone.utc).isoformat(timespec="microseconds"),
            datetime.combine(end, time.max, timezone.utc).isoformat(timespec="microseconds"))


def comparison(ctx, prefs):
    product = product_select(ctx, "compare_product")
    if product is None:
        return
    offers = query(ctx, "offers", product_id=product, active_only=True)
    names = {o["id"]: o["source_name"] for o in offers}
    base = select("Базовое предложение", [None, *names], "compare_base",
                  lambda x: "Без базы" if x is None else names[x])
    rows = query(ctx, "compare", product, base_offer_id=base, stale_hours=prefs["stale_hours"])
    sort = select("Сортировка", ["Источник", "Цена"], "compare_sort")
    rows.sort(key=lambda r: r["source_name"] if sort == "Источник" else (r["currency"] or "", r["price_minor"] is None, r["price_minor"] or 0))
    table(rows, ["source_name", "price_minor", "currency", "stock", "observed_at", "delta_minor",
                 "base_delta_minor", "stale", "minimum"])
    from .reports import download
    download(rows, "Сравнение цен", "compare_export")


def history(ctx, prefs):
    product = product_select(ctx, "history_product")
    source = source_select(ctx, "history_source")
    start, end = period("history")
    if product is None:
        return
    rows = query(ctx, "history", product_id=product, source_id=source, start=start, end=end)
    chart_history(rows)
    table(rows, ["source_name", "price_minor", "currency", "stock", "observed_at"])


def changes(ctx, prefs):
    source = source_select(ctx, "events_source")
    start, end = period("events")
    categories = sorted({p["category"] for p in query(ctx, "products")})
    category = select("Категория", [None, *categories], "events_category", lambda x: x or "Все категории")
    kinds = {"price_up": "Повышение", "price_down": "Снижение", "stock_in": "Появление",
             "stock_out": "Исчезновение", "significant": "Существенное изменение"}
    kind = select("Тип изменения", [None, *kinds], "events_kind", lambda x: kinds.get(x, "Все типы"))
    rows = query(ctx, "events", source_id=source, start=start, end=end, kind=kind, category=category)
    min_percent = st.number_input("Минимальное изменение, %", min_value=0.0, value=0.0, step=0.5,
                                  key="events_min_percent")
    if min_percent > 0:
        from decimal import Decimal
        rows = [r for r in rows if r["percent"] is not None and
                abs(Decimal(r["percent"])) >= Decimal(str(min_percent))]
    sort = select("Сортировка", ["По дате", "По величине"], "events_sort")
    if sort == "По величине":
        rows.sort(key=lambda r: abs(r["difference_minor"] or 0), reverse=True)
    table(rows, ["product_name", "source_name", "kind", "old_value", "new_value", "difference_minor", "percent", "created_at"])
