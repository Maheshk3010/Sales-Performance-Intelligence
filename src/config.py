"""Settings shared by every step of the project."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
OUT = ROOT / "output"
MODEL_DIR = OUT / "model"  # star-schema tables for Power BI
IMG = ROOT / "docs" / "images"
DB_PATH = OUT / "olist_warehouse.sqlite"

# Dataset: Brazilian E-Commerce Public Dataset by Olist (Kaggle), CC BY-NC-SA 4.0.
# Download mirror: gzipped copies of the original CSVs in the cognitrilha/datasets repository (Git LFS).
MIRROR = "https://media.githubusercontent.com/media/cognitrilha/datasets/main/olist_dataset/"
FILES_SHA256 = {
    "olist_customers_dataset.csv.gz": "e2069143911dd18c8e282ef5efbbe45f867ed856d391590637529fc7a82c762d",
    "olist_order_items_dataset.csv.gz": "182c10e9fe313f2ddf9f819f7f65f3d74ca230c249b8191dc90ea73112f8832f",
    "olist_order_payments_dataset.csv.gz": "111b1e2b1dec1e58e4cce9f52c041b5a9942e5e9f18376617a6a6cc9acf4e308",
    "olist_order_reviews_dataset.csv.gz": "a8f769a1de8f48ec5bea53d4caf3ec22a071352f66cfb54ec39e1e02954c73fa",
    "olist_orders_dataset.csv.gz": "c1b19a77b94742418f8e0921bfb202a72d103c8d98a576eeab7017ab16c57051",
    "olist_products_dataset.csv.gz": "a52884fbca3443b78165fd571341390675e989bcca5bafbb9c875a48d63a7c59",
    "olist_sellers_dataset.csv.gz": "4c472a6b10e4259bf8e6e5749eae81251fa23daf45ddee9de0d498802fe58a2d",
    "product_category_name_translation.csv.gz": "1b9d9de1dc100b476229e4fc5b7a8ceff9241eb4792b1e091c7369b923df2017",
}
EXPECTED_ROWS = {
    "olist_customers_dataset": 99_441,
    "olist_order_items_dataset": 112_650,
    "olist_order_payments_dataset": 103_886,
    "olist_order_reviews_dataset": 99_224,
    "olist_orders_dataset": 99_441,
    "olist_products_dataset": 32_951,
    "olist_sellers_dataset": 3_095,
    "product_category_name_translation": 71,
}

# Analysis window: full months with normal volume. Sep 2016 - Dec 2016 has very few orders
# (329 in total) and Sep - Oct 2018 only 20, so both ends are excluded.
FIRST_MONTH = "2017-01"
LAST_MONTH = "2018-08"
