import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from olist import answer


class Reports(unittest.TestCase):
    def test_reports(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "orders.db"
            self.assertFalse(answer("Olist monthly sales", path)["sources"])
            with closing(sqlite3.connect(path)) as db:
                db.executescript("""
                CREATE TABLE orders(order_id, customer_id, order_status, order_purchase_timestamp,order_delivered_customer_date,order_estimated_delivery_date);
                INSERT INTO orders VALUES
                (1,1,'delivered','2018-02-12','2018-02-15 18:00','2018-02-15'),
                (2,2,'delivered','2018-03-04','2018-03-11','2018-03-10'),
                (3,2,'canceled','2018-02-10',null,null);
                CREATE TABLE customers(customer_id,customer_state);
                INSERT INTO customers VALUES(1,'SP'),(2,'RJ');
                CREATE TABLE order_items(order_id,product_id,price);
                INSERT INTO order_items VALUES (1,1,100),(1,1,150),(2,1,200),(3,1,900);
                CREATE TABLE products(product_id,product_category_name);
                INSERT INTO products VALUES(1,'roupas');
                CREATE TABLE translation(product_category_name,product_category_name_english);
                """)

            def rows(question):
                return answer(question, path)["sources"][0]["rows"]

            self.assertEqual(rows("monthly sales"), {"2018-02": 2.5, "2018-03": 2})
            self.assertEqual(rows("category sales"), {"roupas": 4.5})
            self.assertEqual(rows("late deliveries"), {"RJ": 1})
            self.assertEqual(rows("status"), {"delivered": 2, "canceled": 1})
