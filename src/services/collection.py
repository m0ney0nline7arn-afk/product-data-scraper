"""Запуск сбора и атомарная запись наблюдения вместе с событиями."""

import json
import logging
from decimal import Decimal

from src.adapters import HtmlAdapter, SourceError
from src.validation import normalize_price, normalize_stock, normalize_time, utc_now
from .changes import detect_changes

logger = logging.getLogger(__name__)


def save_observation(repo, offer_id, run_id, raw, observed_at=None, threshold="5"):
    with repo.db.connect() as conn:
        conn.execute("BEGIN IMMEDIATE")
        return insert_observation(conn, offer_id, run_id, raw, observed_at, threshold)


def insert_observation(conn, offer_id, run_id, raw, observed_at=None, threshold="5"):
    if not str(raw.get("name") or "").strip():
        raise ValueError("Название отсутствует")
    minor, currency = normalize_price(raw.get("price"), raw.get("currency"))
    stock = normalize_stock(raw.get("stock"))
    timestamp = normalize_time(observed_at)
    existing = conn.execute("SELECT id FROM observations WHERE offer_id=? AND run_id=?",
                                (offer_id, run_id)).fetchone()
    if existing:
        return existing["id"]
    previous = conn.execute(
            "SELECT * FROM observations WHERE offer_id=? ORDER BY observed_at DESC,id DESC LIMIT 1",
            (offer_id,),
    ).fetchone()
    if previous and timestamp < previous["observed_at"]:
        raise ValueError("Наблюдение старше последней записи")
    current = dict(price_minor=minor, currency=currency, stock=stock)
    observation_id = conn.execute(
            "INSERT INTO observations(offer_id,run_id,price_minor,currency,stock,observed_at) VALUES(?,?,?,?,?,?)",
            (offer_id, run_id, minor, currency, stock, timestamp),
    ).lastrowid
    for event in detect_changes(previous, current, threshold):
        conn.execute(
                "INSERT INTO change_events(observation_id,previous_id,kind,old_value,new_value,difference_minor,percent,created_at) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (observation_id, previous["id"], event["kind"], event["old_value"], event["new_value"],
                 event["difference_minor"], event["percent"], timestamp),
        )
    conn.execute("UPDATE sources SET last_success_at=? WHERE id=(SELECT source_id FROM offers WHERE id=?)",
                 (timestamp, offer_id))
    return observation_id


def collect(repo, source_ids=None, product_ids=None, threshold="5", progress=None, cancelled=None, adapter=None):
    if Decimal(str(threshold)) < 0:
        raise ValueError("Порог не может быть отрицательным")
    offers = [f for f in repo.offers(active_only=True)
              if (source_ids is None or f["source_id"] in source_ids)
              and (product_ids is None or f["product_id"] in product_ids)]
    selected = sorted(set(source_ids if source_ids is not None else (f["source_id"] for f in offers)))
    with repo.db.connect() as conn:
        run_id = conn.execute(
            "INSERT INTO collection_runs(started_at,source_ids,planned,status) VALUES(?,?,?,'running')",
            (utc_now(), json.dumps(selected), len(offers)),
        ).lastrowid
    own_adapter = adapter is None
    adapter = adapter or HtmlAdapter()
    success = failed = skipped = 0
    was_cancelled = False
    internal_error = False
    try:
        for index, offer in enumerate(offers):
            if cancelled and cancelled():
                was_cancelled = True
                skipped = len(offers) - index
                break
            raw = None
            try:
                if offer["adapter"] not in {"html", "books"}:
                    raise SourceError("Адаптер требует настройки")
                raw = adapter.extract(offer)
                save_observation(repo, offer["id"], run_id, raw, threshold=threshold)
                success += 1
            except (SourceError, ValueError) as exc:
                failed += 1
                with repo.db.connect() as conn:
                    conn.execute("INSERT INTO collection_errors(run_id,offer_id,reason,created_at) VALUES(?,?,?,?)",
                                 (run_id, offer["id"], str(exc), utc_now()))
                    if raw is not None and isinstance(exc, ValueError):
                        fields = {key: str(raw[key])[:500] if raw.get(key) is not None else None
                                  for key in ("name", "price", "currency", "stock")}
                        conn.execute(
                            "INSERT INTO rejected_records(run_id,offer_id,fields_json,reason,created_at) VALUES(?,?,?,?,?)",
                            (run_id, offer["id"], json.dumps(fields, ensure_ascii=False), str(exc), utc_now()),
                        )
                logger.warning("Ошибка сбора привязки %s: %s", offer["id"], exc)
            if progress:
                progress(index + 1, len(offers), success, failed)
    except Exception as exc:
        # Не теряем сведения о незавершённых записях при внутреннем сбое.
        skipped = len(offers) - success - failed
        with repo.db.connect() as conn:
            conn.execute("INSERT INTO collection_errors(run_id,reason,created_at) VALUES(?,?,?)",
                         (run_id, "Внутренняя ошибка выполнения сбора", utc_now()))
        logger.error("Внутренняя ошибка запуска %s (%s)", run_id, type(exc).__name__)
        internal_error = True
    finally:
        if own_adapter:
            adapter.close()
    if was_cancelled:
        status = "cancelled"
    elif failed or skipped or internal_error:
        status = "partial" if success else "error"
    else:
        status = "success"
    with repo.db.connect() as conn:
        conn.execute("UPDATE collection_runs SET finished_at=?,succeeded=?,failed=?,skipped=?,status=? WHERE id=?",
                     (utc_now(), success, failed, skipped, status, run_id))
    return run_id
