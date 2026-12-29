from datetime import datetime
import json
import streamlit as st

from src.adapters.html import DEMO_SCENARIOS
from src.services import collect
from .common import UiAdapter, VALUES, changed, multiselect, query, select, source_select, table

SCENARIO_NAMES = dict(zip(DEMO_SCENARIOS, (
    "Автоматические изменения", "Обычный сбор", "Снижение цены", "Повышение цены",
    "Изменение наличия", "Нет цены", "Некорректный HTML", "Временная ошибка")))


def render(ctx, prefs):
    source = source_select(ctx, "collect_source")
    products = query(ctx, "products", active=True)
    names = {p["id"]: f'{p["sku"]} · {p["name"]}' for p in products}
    selected = multiselect("Товары", list(names), "collect_products", names.get)
    st.caption("Пустой список означает все активные товары.")
    scenario = "auto"
    if ctx.mode == "demo":
        scenario = select("Сценарий", list(DEMO_SCENARIOS), "collect_scenario", SCENARIO_NAMES.get)
    if st.button("Начать сбор", type="primary", disabled=not products):
        bar = st.progress(0, text="Подготовка сбора")
        summary = st.empty()
        def progress(done, total, success, failed):
            bar.progress(done / total if total else 1, text=f"Обработано {done} из {total}")
            summary.write(f"Успешно · {success} / Ошибок · {failed}")
        adapter = UiAdapter(ctx, scenario)
        try:
            run_id = collect(ctx.repo, [source] if source is not None else None, selected or None,
                             threshold=prefs["change_threshold"], progress=progress, adapter=adapter)
        finally:
            adapter.close()
        changed(f"Запуск {run_id} завершён. Результат доступен в журнале запусков.")
    st.subheader("Последние запуски")
    table(query(ctx, "runs")[:10], ["id", "started_at", "status", "succeeded", "failed", "skipped"])


def runs(ctx, prefs):
    rows = query(ctx, "runs")
    for row in rows:
        if row["finished_at"]:
            row["duration"] = round((datetime.fromisoformat(row["finished_at"]) -
                                     datetime.fromisoformat(row["started_at"])).total_seconds(), 2)
    table(rows, ["id", "started_at", "finished_at", "duration", "status", "planned", "succeeded", "skipped", "failed"])
    if not rows:
        return
    mapping = {r["id"]: r for r in rows}
    run = select("Запуск", list(mapping), "run_detail",
                 lambda x: f'{x} · {VALUES.get(mapping[x]["status"])} · {mapping[x]["started_at"][:16]}')
    st.write(f"Длительность · {mapping[run].get('duration', '—')} с")
    sources = {s["id"]: s["name"] for s in query(ctx, "sources")}
    selected = json.loads(mapping[run]["source_ids"])
    st.write("Источники · " + (", ".join(sources.get(i, str(i)) for i in selected) or "Не выбраны"))
    table(query(ctx, "errors", run_id=run), ["product_name", "source_name", "reason", "created_at"])
