
from src.parser import parse_products, parse_next_page, parse_category_links


SAMPLE_HTML = """
<html>
<body>
    <article class="product_pod">
        <h3>
            <a href="catalogue/test-book_1/index.html"
               title="Test Book">Test Book</a>
        </h3>
        <p class="price_color">£25.99</p>
        <p class="star-rating Three"></p>
        <p class="instock availability">In stock</p>
    </article>

    <li class="next">
        <a href="page-2.html">next</a>
    </li>
</body>
</html>
"""


def test_parse_products():
    products = parse_products(
        SAMPLE_HTML,
        "https://books.toscrape.com/",
        "Travel",
    )

    assert len(products) == 1

    product = products[0]

    assert product["product_name"] == "Test Book"
    assert product["price"] == "£25.99"
    assert product["rating"] == 3
    assert product["availability"] == "In stock"
    assert product["category"] == "Travel"
    assert product["product_url"] == (
        "https://books.toscrape.com/catalogue/test-book_1/index.html"
    )


def test_parse_empty_page():
    products = parse_products(
        "<html><body></body></html>",
        "https://books.toscrape.com/",
    )

    assert products == []


def test_parse_next_page():
    next_url = parse_next_page(
        SAMPLE_HTML,
        "https://books.toscrape.com/",
    )

    assert next_url == "https://books.toscrape.com/page-2.html"


def test_parse_missing_next_page():
    next_url = parse_next_page(
        "<html><body></body></html>",
        "https://books.toscrape.com/",
    )

    assert next_url is None


def test_parse_category_links():
    html = """
    <ul class="nav-list">
        <ul>
            <li>
                <a href="catalogue/category/books/travel_2/index.html">
                    Travel
                </a>
            </li>
        </ul>
    </ul>
    """

    categories = parse_category_links(
        html,
        "https://books.toscrape.com/",
    )

    assert len(categories) == 1
    assert categories[0]["name"] == "Travel"
    assert categories[0]["url"].endswith("travel_2/index.html")
