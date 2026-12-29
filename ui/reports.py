from functools import partial

import pandas as pd
import streamlit as st

from src.report_export import prepare_report, excel_bytes, csv_bytes, report_filename
from src.services.reports import REPORT_TYPES
from .common import multiselect, query, select


def download(rows, title, key, kind=REPORT_TYPES[0], delimiter=";"):
    if not rows:
        return
    report = prepare_report(rows, kind)
    filename = report_filename(title, kind)
    left, right = st.columns(2)
    left.download_button("Скачать Excel", partial(excel_bytes, report, title),
                         file_name=filename + ".xlsx", key=key + "_xlsx", on_click="ignore",
                         mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    right.download_button("Скачать CSV", partial(csv_bytes, report, delimiter),
                          file_name=filename + ".csv", key=key + "_csv", mime="text/csv", on_click="ignore")


def render(ctx, prefs):
    from .analytics import period
    kind = select("Тип отчёта", list(REPORT_TYPES), "report_kind")
    sources = {s["id"]: s["name"] for s in query(ctx, "sources")}
    selected_sources = multiselect("Источники", list(sources), "report_sources", sources.get)
    categories = sorted({p["category"] for p in query(ctx, "products")})
    selected_categories = multiselect("Категории", categories, "report_categories")
    st.caption("Пустой выбор источников или категорий включает все значения.")
    start, end = period("report")
    run = None
    if kind in ("Результаты запуска", "Ошибки"):
        runs = {r["id"]: r for r in query(ctx, "runs")}
        if not runs:
            st.info("Запусков пока нет.")
            return
        options = ([None] if kind == "Ошибки" else []) + list(runs)
        run = select("Запуск", options, "report_run",
                     lambda x: "Все запуски" if x is None else f'{x} · {runs[x]["started_at"][:16]}')
    rows = query(ctx, "report", kind, start=start, end=end, source_ids=tuple(selected_sources) or None,
                 categories=tuple(selected_categories) or None, run_id=run)
    st.write(f"Строк в отчёте · {len(rows)}")
    if rows:
        preview = prepare_report(rows[:200], kind)
        frame = pd.DataFrame(preview.rows, columns=preview.headers)
        if kind == "Изменения":
            for column in ("Было", "Стало"):
                frame[column] = frame[column].map(str)
        st.dataframe(frame, hide_index=True,
                     alt="Предварительный просмотр отчёта")
        if len(rows) > 200:
            st.caption("Показаны первые 200 строк. В файл попадёт вся выборка.")
        download(rows, prefs["report_title"], "report", kind, prefs["csv_delimiter"])
    else:
        st.info("Нет данных для выбранных условий.")
