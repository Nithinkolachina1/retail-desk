import os
import sqlite3
from contextlib import closing
from pathlib import Path


def report(metric, region):
    expression = {
        "revenue": "SUM(dollars)",
        "orders": "COUNT(*)",
        "average": "AVG(dollars)",
    }[metric]
    sql = f"SELECT region, {expression} FROM orders"
    url = os.getenv("DATABASE_URL")
    if url:
        import psycopg

        connection = psycopg.connect(url, options="-c default_transaction_read_only=on")
    else:
        connection = sqlite3.connect(":memory:")
        connection.executescript(Path("sample.sql").read_text())
    with closing(connection) as db:
        if region:
            sql += " WHERE region = " + ("%s" if url else "?")
        sql += " GROUP BY region ORDER BY region"
        rows = db.execute(sql, (region,) if region else ()).fetchall()
    return {"sql": sql, "region": region, "rows": {k: float(v) for k, v in rows}}
