
import logging

import pandas as pd

from src.config import PRODUCT_FIELDS

logger = logging.getLogger(__name__)


def process_products(products: list[dict]) -> pd.DataFrame:
    if not products:
        logger.warning("No products received for processing")
        return pd.DataFrame(columns=PRODUCT_FIELDS)

    df = pd.DataFrame(products)

    # Ensure consistent columns
    df = df.reindex(columns=PRODUCT_FIELDS)

    # Clean text fields
    text_columns = [
        "product_name",
        "availability",
        "category",
        "product_url",
        "source_url",
    ]

    for column in text_columns:
        df[column] = df[column].fillna("").astype(str).str.strip()

    # Normalize price
    df["price"] = (
        df["price"]
        .fillna("")
        .astype(str)
        .str.strip()
    )

    # Normalize rating
    df["rating"] = pd.to_numeric(
        df["rating"],
        errors="coerce"
    ).astype("Int64")

    # Remove records without product names or URLs
    df = df[
        (df["product_name"] != "")
        & (df["product_url"] != "")
    ]

    # Remove duplicate products by URL
    before = len(df)

    df = df.drop_duplicates(
        subset=["product_url"],
        keep="first"
    )

    removed = before - len(df)

    logger.info(
        "Processing completed | Products: %s | Duplicates removed: %s",
        len(df),
        removed
    )

    return df.reset_index(drop=True)
