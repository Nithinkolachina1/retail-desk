"""Build a small read-only reporting database from Olist's public archive."""

import csv
import hashlib
import io
import json
import sqlite3
import sys
import urllib.request
from contextlib import closing
from decimal import Decimal
from pathlib import Path
from zipfile import ZipFile

SOURCE = "https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce"
SHA = "967e41e04fc306fe604e2a693f488995a8b41e5047418f8a5c8e4abd6deca784"
TABLES = {
    "customers": "customer_id customer_state",
    "orders": "order_id customer_id order_status order_purchase_timestamp order_delivered_customer_date order_estimated_delivery_date",
    "order_items": "order_id product_id seller_id price",
    "products": "product_id product_category_name",
    "order_reviews": "order_id review_score",
    "translation": "product_category_name product_category_name_english",
}
REPORTS = {
    "category": (
        "Delivered item sales by category (BRL)",
        """
SELECT coalesce(product_category_name_english,product_category_name,'unknown') AS category,
round(sum(price)/100.0,2) AS sales
FROM orders JOIN order_items USING(order_id) JOIN products USING(product_id)
LEFT JOIN translation USING(product_category_name)
WHERE order_status='delivered' GROUP BY category ORDER BY sales DESC, category""",
    ),
    "monthly": (
        "Delivered item sales by purchase month (BRL)",
        """
SELECT substr(order_purchase_timestamp,1,7) AS month, round(sum(price)/100.0,2) AS sales
FROM orders JOIN order_items USING(order_id) WHERE order_status='delivered'
GROUP BY month ORDER BY month""",
    ),
    "late": (
        "Late deliveries by customer state",
        """
SELECT customer_state, count(*) AS late_orders FROM orders JOIN customers USING(customer_id)
WHERE order_status='delivered' AND date(order_delivered_customer_date)>date(order_estimated_delivery_date)
GROUP BY customer_state ORDER BY late_orders DESC,customer_state""",
    ),
    "reviews": (
        "Mean score across reviews",
        "SELECT 'All reviews',round(avg(review_score),3) FROM order_reviews",
    ),
    "status": (
        "Order counts by status",
        "SELECT order_status,count(*) AS orders FROM orders GROUP BY order_status ORDER BY orders DESC,order_status",
    ),
}


def records(archive, table):
    name = (
        "product_category_name_translation.csv"
        if table == "translation"
        else f"olist_{table}_dataset.csv"
    )
    with io.TextIOWrapper(archive.open(name), encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def build(path, target):
    if not path.exists():
        urllib.request.urlretrieve(SOURCE, path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA:
        raise ValueError(
            "Expected the original Olist archive. Check the download and version."
        )
    temp = target.with_suffix(".building")
    if temp.exists():
        raise FileExistsError(temp)
    counts = {}
    with ZipFile(path) as archive, closing(sqlite3.connect(temp)) as db, db:
        for table, names in TABLES.items():
            fields = names.split()
            db.execute(
                f"CREATE TABLE {table} ("
                + ",".join(
                    f + " INTEGER" if f == "price" else f + " TEXT" for f in fields
                )
                + ")"
            )
            values = (
                [int(Decimal(row[k]) * 100) if k == "price" else row[k] for k in fields]
                for row in records(archive, table)
            )
            db.executemany(
                f"INSERT INTO {table} VALUES (" + ",".join("?" for _ in fields) + ")",
                values,
            )
            counts[table] = db.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            if table != "order_reviews":
                unique = "" if table == "order_items" else "UNIQUE"
                db.execute(f"CREATE {unique} INDEX idx_{table} ON {table}({fields[0]})")
        delivered = {
            r["order_id"]
            for r in records(archive, "orders")
            if r["order_status"] == "delivered"
        }
        gross = sum(
            Decimal(r["price"])
            for r in records(archive, "order_items")
            if r["order_id"] in delivered
        )
        for key in ("monthly", "category"):
            if sum(Decimal(str(v)) for _, v in db.execute(REPORTS[key][1])) != gross:
                raise ValueError(f"{key} totals failed reconciliation")
        stats = {
            "sha256": SHA,
            "rows": counts,
            "delivered_item_brl": str(gross),
            "first_rows": {
                k: db.execute(sql).fetchone() for k, (_, sql) in REPORTS.items()
            },
        }
    temp.replace(target)
    return stats


def answer(question, path=Path("olist.db")):
    words = question.lower()
    key = next(
        (
            key
            for phrase, key in [
                ("categor", "category"),
                ("month", "monthly"),
                ("late", "late"),
                ("delay", "late"),
                ("review", "reviews"),
                ("status", "status"),
            ]
            if phrase in words
        ),
        None,
    )
    if not key:
        return {
            "answer": "Ask about Olist category sales, monthly sales, late deliveries, review scores or order status.",
            "sources": [],
        }
    if not path.is_file():
        return {
            "answer": "Run python olist.py to import the Olist archive first.",
            "sources": [],
        }
    title, sql = REPORTS[key]
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        rows = dict(db.execute(sql))
    return {
        "answer": title
        + "\n"
        + "\n".join(f"{label}: {value:,}" for label, value in rows.items()),
        "sources": [{"dataset": "Olist", "sha256": SHA, "sql": sql, "rows": rows}],
    }


if __name__ == "__main__":
    print(
        json.dumps(
            build(
                Path(sys.argv[1] if len(sys.argv) > 1 else "olist.zip"),
                Path("olist.db"),
            ),
            indent=2,
        )
    )
