import argparse

from src.adapters import HtmlAdapter
from src.adapters.html import DEMO_SCENARIOS
from src.services import collect
from src.storage import Database, Repository
from .seed import DEFAULT_DEMO, create_demo, require_demo
from .server import make_server


def main():
    parser = argparse.ArgumentParser(description="Демонстрационные данные и локальный источник")
    sub = parser.add_subparsers(dest="command", required=True)
    seed = sub.add_parser("seed", help="Создать демонстрационную базу")
    seed.add_argument("--db", default=str(DEFAULT_DEMO))
    seed.add_argument("--port", type=int, default=8765)
    seed.add_argument("--seed", type=int, default=42)
    seed.add_argument("--anchor", help="Дата последнего наблюдения ISO 8601 с часовым поясом")
    seed.add_argument("--reset", action="store_true")
    seed.add_argument("--confirm", action="store_true")
    serve = sub.add_parser("serve", help="Запустить локальный HTTP-источник")
    serve.add_argument("--db", default=str(DEFAULT_DEMO))
    serve.add_argument("--port", type=int, default=8765)
    run = sub.add_parser("collect", help="Проверить сбор через запущенный локальный источник")
    run.add_argument("--db", default=str(DEFAULT_DEMO))
    run.add_argument("--product", type=int, default=1, help="Внутренний ID товара")
    run.add_argument("--scenario", choices=DEMO_SCENARIOS, default="auto")
    args = parser.parse_args()
    try:
        if args.command == "seed":
            path = create_demo(args.db, reset=args.reset, confirmed=args.confirm, seed=args.seed,
                               anchor=args.anchor,
                               base_url=f"http://127.0.0.1:{args.port}")
            print(f"Демонстрационная база: {path}")
        elif args.command == "collect":
            repo = Repository(Database(require_demo(args.db)))
            adapter = HtmlAdapter(demo_scenario=args.scenario)
            try:
                run_id = collect(repo, product_ids=[args.product], adapter=adapter)
            finally:
                adapter.close()
            result = repo.runs()[0]
            print(f"Запуск {run_id}: {result['status']}, успешно {result['succeeded']}, ошибок {result['failed']}")
        else:
            server = make_server(args.db, args.port)
            print(f"Локальный источник: http://127.0.0.1:{server.server_port}")
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                server.server_close()
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Ошибка: {exc}\n")


if __name__ == "__main__":
    main()
