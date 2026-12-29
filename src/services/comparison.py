"""Сравнение последних успешных наблюдений по товару."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal


def compare_offers(repo, product_id, base_offer_id=None, stale_hours=24, now=None):
    return current_offers(repo, product_id, base_offer_id, stale_hours, now)


def current_offers(repo, product_id=None, base_offer_id=None, stale_hours=24, now=None):
    now = now or datetime.now(timezone.utc)
    if stale_hours < 0:
        raise ValueError("Срок устаревания не может быть отрицательным")
    offers = repo.offers(product_id=product_id, active_only=True)
    latest = {}
    for row in repo.history(product_id=product_id):
        latest.setdefault(row["offer_id"], []).append(row)
    result = []
    for offer in offers:
        history = latest.get(offer["id"], [])
        current = history[0] if history else None
        previous = history[1] if len(history) > 1 else None
        delta = None
        if current and previous and current["currency"] == previous["currency"]:
            delta = current["price_minor"] - previous["price_minor"]
        result.append(dict(
            offer_id=offer["id"], product_id=offer["product_id"], product_name=offer["product_name"],
            category=offer["category"], sku=offer["sku"], source_id=offer["source_id"], source_name=offer["source_name"],
            price_minor=current["price_minor"] if current else None,
            currency=current["currency"] if current else None,
            stock=current["stock"] if current else "unknown",
            observed_at=current["observed_at"] if current else None,
            stale=not current or now - datetime.fromisoformat(current["observed_at"]) > timedelta(hours=stale_hours),
            delta_minor=delta, base_delta_minor=None, minimum=False,
        ))
    base = next((row for row in result if row["offer_id"] == base_offer_id), None)
    for row in result:
        if base and row["currency"] and row["currency"] == base["currency"]:
            row["base_delta_minor"] = row["price_minor"] - base["price_minor"]
    minimum = {}
    for row in result:
        if row["price_minor"] is not None and row["stock"] == "in_stock":
            key = (row["product_id"], row["currency"])
            minimum[key] = min(minimum.get(key, row["price_minor"]), row["price_minor"])
    for row in result:
        key = (row["product_id"], row["currency"])
        row["minimum"] = key in minimum and row["stock"] == "in_stock" and row["price_minor"] == minimum[key]
    return result
