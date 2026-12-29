"""Формирование событий по двум последовательным наблюдениям."""

from decimal import Decimal


def detect_changes(previous, current, threshold="5"):
    if previous is None:
        return []
    events = []
    old, new = previous["price_minor"], current["price_minor"]
    if previous["currency"] == current["currency"] and old != new:
        delta = new - old
        percent = (Decimal(delta) * 100 / Decimal(old)).quantize(Decimal("0.01")) if old else None
        event = dict(kind="price_up" if delta > 0 else "price_down",
                     old_value=str(old), new_value=str(new), difference_minor=delta,
                     percent=str(percent) if percent is not None else None)
        events.append(event)
        if percent is not None and abs(percent) >= Decimal(str(threshold)):
            events.append({**event, "kind": "significant"})
    before, after = previous["stock"], current["stock"]
    if before != after and before != "unknown" and after != "unknown":
        events.append(dict(kind="stock_in" if after == "in_stock" else "stock_out",
                           old_value=before, new_value=after, difference_minor=None, percent=None))
    return events
