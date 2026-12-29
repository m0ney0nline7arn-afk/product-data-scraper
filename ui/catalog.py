import json
import streamlit as st

from src.services.catalog import import_catalog
from .common import action, product_select, query, select, source_select, table


def render(ctx, prefs):
    search = st.text_input("Поиск по названию или артикулу", key="catalog_search")
    categories = sorted({p["category"] for p in query(ctx, "products")})
    category = select("Категория", [None, *categories], "catalog_category", lambda x: x or "Все категории")
    active = select("Статус", [None, True, False], "catalog_active",
                    lambda x: "Все" if x is None else "Активные" if x else "Отключённые")
    table(query(ctx, "products", search=search, category=category, active=active),
          ["sku", "name", "category", "brand", "source_count", "last_observed_at", "active"])
    with st.expander("Добавить товар"):
        with st.form("new_product"):
            sku = st.text_input("Артикул")
            name = st.text_input("Название")
            brand = st.text_input("Бренд")
            category_new = st.text_input("Категория")
            unit = st.text_input("Единица измерения", "шт.")
            if st.form_submit_button("Добавить"):
                action(lambda: ctx.repo.save_product(sku, name, brand, category_new, unit))
    with st.expander("Импортировать каталог"):
        file = st.file_uploader("CSV или Excel со столбцами sku, name, brand, category, unit",
                                type=["csv", "xlsx"])
        if file and st.button("Импортировать"):
            try:
                result = import_catalog(ctx.repo, file.getvalue(), file.name.rsplit(".", 1)[-1])
                from .common import read
                read.clear()
                st.success(f"Добавлено товаров · {result['created']}")
                if result["errors"]:
                    st.warning("Есть строки с ошибками")
                    st.json(result["errors"])
            except (ValueError, OSError) as exc:
                st.error(str(exc))
    product = product_select(ctx, "catalog_product")
    if product is None:
        return
    item = next(p for p in query(ctx, "products") if p["id"] == product)
    with st.expander("Редактировать товар"):
        with st.form("edit_product"):
            sku = st.text_input("Артикул", item["sku"])
            name = st.text_input("Название", item["name"])
            brand = st.text_input("Бренд", item["brand"])
            category = st.text_input("Категория", item["category"])
            unit = st.text_input("Единица измерения", item["unit"])
            active = st.checkbox("Активен", bool(item["active"]))
            if st.form_submit_button("Сохранить"):
                action(lambda: ctx.repo.save_product(sku, name, brand, category, unit, active, product))
        if st.button("Отключить товар", disabled=not item["active"]):
            action(lambda: ctx.repo.save_product(item["sku"], item["name"], item["brand"], item["category"],
                                                 item["unit"], False, product), "Товар отключён")
    st.subheader("Предложения товара")
    table(query(ctx, "compare", product, stale_hours=prefs["stale_hours"]),
          ["source_name", "price_minor", "currency", "stock", "observed_at", "stale"])
    with st.expander("Привязки предложений"):
        offers = query(ctx, "offers", product_id=product)
        table(offers, ["id", "source_name", "locator", "external_sku", "active"])
        ids = {o["id"]: o for o in offers}
        offer_id = select("Привязка", [None, *ids], "edit_offer", lambda x: "Новая" if x is None else ids[x]["locator"])
        old = ids.get(offer_id, {})
        if old:
            source = old["source_id"]
            st.caption(f"Источник привязки · {old['source_name']}")
        else:
            source = source_select(ctx, "offer_source", False)
        with st.form("offer_form"):
            locator = st.text_input("Адрес или путь", old.get("locator", ""))
            external = st.text_input("Артикул источника", old.get("external_sku", ""))
            extraction = st.text_area("Правила HTML в формате JSON", old.get(
                "extraction_json", '{"name":"h1","price":".price","stock":".stock"}'))
            active = st.checkbox("Привязка активна", bool(old.get("active", True)))
            if st.form_submit_button("Сохранить привязку", disabled=source is None):
                action(lambda: ctx.repo.save_offer(product, old.get("source_id", source), locator, external,
                                                   active, json.loads(extraction), offer_id))
    st.subheader("История товара")
    table(query(ctx, "history", product_id=product)[:30],
          ["source_name", "price_minor", "currency", "stock", "observed_at"])
    st.subheader("Последние изменения товара")
    table(query(ctx, "events", product_id=product)[:10],
          ["source_name", "kind", "old_value", "new_value", "created_at"])
