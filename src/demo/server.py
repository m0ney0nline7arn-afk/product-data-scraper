"""Локальный HTTP-источник для демонстрации обычного HTML-адаптера."""

from contextlib import contextmanager
from decimal import Decimal
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Lock, Thread
from urllib.parse import parse_qs, urlsplit

from src.storage import Database
from src.adapters.html import DEMO_SCENARIOS
from .seed import require_demo

def make_server(path, port=8765):
    db = Database(require_demo(path))
    temporary_seen = set()
    lock = Lock()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_GET(self):
            url = urlsplit(self.path)
            scenario = parse_qs(url.query).get("scenario", ["auto"])[0]
            if scenario not in DEMO_SCENARIOS:
                self.send_error(400, "Unknown scenario")
                return
            with db.connect() as conn:
                conn.execute("BEGIN IMMEDIATE")
                row = conn.execute(
                    "SELECT f.offer_id,f.price_minor,f.stock,f.step,p.name FROM demo_feed f "
                    "JOIN offers o ON o.id=f.offer_id JOIN products p ON p.id=o.product_id WHERE o.locator=?",
                    (url.path,),
                ).fetchone()
                if not row:
                    self.send_error(404)
                    return
                if scenario == "temporary":
                    with lock:
                        first = row["offer_id"] not in temporary_seen
                        temporary_seen.add(row["offer_id"])
                    if first:
                        self.send_error(503)
                        return
                price, stock = row["price_minor"], row["stock"]
                action = scenario
                if action == "auto":
                    action = ("down", "up", "stock", "normal")[row["offer_id"] % 4]
                if action in {"down", "up", "stock"}:
                    if action == "down":
                        price = max(1, price * 98 // 100)
                    elif action == "up":
                        price = price * 102 // 100
                    else:
                        stock = "out_of_stock" if stock == "in_stock" else "in_stock"
                    conn.execute("UPDATE demo_feed SET price_minor=?,stock=?,step=step+1 WHERE offer_id=?",
                                 (price, stock, row["offer_id"]))
                if action == "invalid":
                    body = "<html><body>Карточка недоступна</body></html>"
                else:
                    price_html = "" if action == "missing" else f'<span class="price">{Decimal(price) / 100:.2f}</span>'
                    stock_text = "В наличии" if stock == "in_stock" else "Нет в наличии"
                    body = (f'<!doctype html><html lang="ru"><meta charset="utf-8"><body>'
                            f'<h1>{escape(row["name"])}</h1>{price_html}'
                            f'<span class="currency">UZS</span><span class="stock">{stock_text}</span></body></html>')
            data = body.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


@contextmanager
def demo_server(path, port=0):
    server = make_server(path, port)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
