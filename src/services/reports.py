"""Подготовка выборок для предварительного просмотра отчётов."""

from src.services.comparison import current_offers

REPORT_TYPES = ("Текущие предложения", "История цен", "Изменения", "Результаты запуска", "Ошибки")


def report_rows(repo, kind, start=None, end=None, source_id=None, category=None, run_id=None,
                source_ids=None, categories=None):
    if kind == REPORT_TYPES[0]:
        rows = current_offers(repo)
    elif kind == REPORT_TYPES[1]:
        rows = repo.history(start=start, end=end)
    elif kind == REPORT_TYPES[2]:
        rows = repo.events(start=start, end=end)
    elif kind == REPORT_TYPES[3]:
        if run_id is None:
            raise ValueError("Выберите запуск")
        rows = [{**r, "status": "success"} for r in repo.history(start=start, end=end, run_id=run_id)]
        rows += [{**r, "status": "error"} for r in repo.errors(run_id)]
    elif kind == REPORT_TYPES[4]:
        rows = repo.errors(run_id)
    else:
        raise ValueError("Неизвестный отчёт")
    return [r for r in rows if (source_id is None or r.get("source_id") == source_id)
            and (source_ids is None or r.get("source_id") in source_ids)
            and (categories is None or r.get("category") in categories)
            and (category is None or r.get("category") == category)
            and (not start or not (r.get("observed_at") or r.get("created_at")) or
                 (r.get("observed_at") or r.get("created_at")) >= start)
            and (not end or not (r.get("observed_at") or r.get("created_at")) or
                 (r.get("observed_at") or r.get("created_at")) <= end)]
