import streamlit as st
from collections import Counter

from .common import chart_history, product_select, query, select, table


def render(ctx, prefs):
    products = query(ctx, "products")
    sources = query(ctx, "sources")
    runs = query(ctx, "runs")
    events = query(ctx, "events")
    from datetime import datetime, timedelta, timezone
    days = select("Период изменений, дней", [7, 14, 30], "overview_days")
    cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    recent = [e for e in events if e["created_at"] >= cutoff]
    active = [p for p in products if p["active"]]
    offers = query(ctx, "current", stale_hours=prefs["stale_hours"])
    metrics = [("Товары", len(active)), ("Источники", sum(s["active"] for s in sources)),
               ("Предложения", sum(r["price_minor"] is not None for r in offers)),
               ("Изменения", len(recent)), ("Ошибки", runs[0]["failed"] if runs else 0)]
    for col, (label, value) in zip(st.columns(5), metrics):
        col.metric(label, value, help={"Изменения": "За выбранный период",
                                       "Ошибки": "В последнем запуске"}.get(label))
    product = product_select(ctx, "overview_product")
    if product:
        chart_history(query(ctx, "history", product_id=product))
    st.subheader("Повышения и снижения за период")
    counts = Counter(e["kind"] for e in recent if e["kind"] in ("price_up", "price_down"))
    st.bar_chart({"Повышения": [counts["price_up"]], "Снижения": [counts["price_down"]]})
    st.subheader("Последние изменения")
    table(events[:10], ["product_name", "source_name", "kind", "old_value", "new_value", "created_at"])
    st.subheader("Устаревшие предложения")
    stale = [row for row in offers if row["stale"]]
    table(stale[:50], ["product_name", "source_name", "price_minor", "currency", "observed_at"])
    if st.button("Перейти к сбору"):
        st.session_state.navigation = "Сбор данных"
        st.rerun()
