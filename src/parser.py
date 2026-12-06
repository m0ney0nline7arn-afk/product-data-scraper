
from datetime import datetime, timezone
from urllib.parse import urljoin

from bs4 import BeautifulSoup


RATING_MAP = {
    "One": 1,
    "Two": 2,
    "Three": 3,
    "Four": 4,
    "Five": 5,
}


def create_soup(html: str | bytes) -> BeautifulSoup:
    if isinstance(html, bytes):
        return BeautifulSoup(
            html,
            "html.parser",
            from_encoding="utf-8",
        )

    return BeautifulSoup(html, "html.parser")

def parse_product(card, source_url: str, category: str = "Unknown") -> dict:
    title_element = card.select_one("h3 a")
    price_element = card.select_one(".price_color")
    rating_element = card.select_one(".star-rating")
    availability_element = card.select_one(".availability")

    if title_element is None:
        return {}

    title = title_element.get("title", "").strip()
    relative_url = title_element.get("href", "")

    if not title or not relative_url:
        return {}

    rating_classes = rating_element.get("class", []) if rating_element else []
    rating_name = next(
        (name for name in rating_classes if name in RATING_MAP),
        None
    )

    price = (
        price_element.get_text(strip=True)
        if price_element else None
    )

    availability = (
        availability_element.get_text(" ", strip=True)
        if availability_element else None
    )

    return {
        "product_name": title,
        "price": price,
        "rating": RATING_MAP.get(rating_name),
        "availability": availability,
        "product_url": urljoin(source_url, relative_url),
        "category": category,
        "scraped_at": datetime.now(timezone.utc).isoformat(),
        "source_url": source_url,
    }


def parse_products(html: str | bytes, source_url: str, category: str = "Unknown") -> list[dict]:
    soup = create_soup(html)

    cards = soup.select("article.product_pod")

    products = []

    for card in cards:
        product = parse_product(card, source_url, category)

        if product:
            products.append(product)

    return products


def parse_next_page(html: str | bytes, current_url: str) -> str | None:
    soup = create_soup(html)

    next_link = soup.select_one("li.next a")

    if not next_link:
        return None

    return urljoin(current_url, next_link.get("href", ""))



def parse_category_links(html: str | bytes, base_url: str) -> list[dict]:
    soup = create_soup(html)

    categories = []
    seen_urls = set()

    links = soup.select("ul.nav-list ul li a")

    for link in links:
        name = link.get_text(strip=True)
        href = link.get("href", "")

        if not name or not href:
            continue

        if not href.startswith("catalogue/category/books/"):
            continue

        category_url = urljoin(base_url, href)

        if category_url in seen_urls:
            continue

        seen_urls.add(category_url)

        categories.append({
            "name": name,
            "url": category_url,
        })

    return categories

