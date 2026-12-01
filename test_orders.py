"""Integration checks against a dedicated SQL Server test database (see README)."""
import os
import unittest
from decimal import Decimal
from uuid import uuid4

import cafe_app as app


@unittest.skipUnless(os.getenv("COFFEE_TEST_CONNECTION"), "Set COFFEE_TEST_CONNECTION")
class OrderTests(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        patcher = patch.object(app, "CONN_STR", os.environ["COFFEE_TEST_CONNECTION"])
        patcher.start()
        self.addCleanup(patcher.stop)
        tag = "regression-" + uuid4().hex
        with app.closing(app.get_conn()) as conn, conn:
            cur = conn.cursor()
            cur.execute("INSERT INTO dbo.Customer(full_name) OUTPUT INSERTED.customer_id VALUES (?)", tag)
            self.customer = cur.fetchone()[0]
            cur.execute("INSERT INTO dbo.Category(category_name) OUTPUT INSERTED.category_id VALUES (?)", tag)
            self.category = cur.fetchone()[0]
            self.products = []
            for name in ("Coffee", "Tea"):
                cur.execute("""INSERT INTO dbo.Product(product_name, price, stock, category_id)
                               OUTPUT INSERTED.product_id VALUES (?, 50, 10, ?)""", name, self.category)
                self.products.append(cur.fetchone()[0])
        self.addCleanup(self.remove_fixtures)
        self.pid = self.products[0]
        self.cart = {self.pid: ("Coffee", Decimal("50.00"), 2)}

    def remove_fixtures(self):
        with app.closing(app.get_conn()) as conn, conn:
            cur = conn.cursor()
            cur.execute("""DELETE i FROM dbo.OrderItem i JOIN dbo.OrderTable o ON o.order_id=i.order_id
                           WHERE o.customer_id=?""", self.customer)
            cur.execute("DELETE FROM dbo.OrderTable WHERE customer_id=?", self.customer)
            cur.execute("DELETE FROM dbo.Product WHERE category_id=?", self.category)
            cur.execute("DELETE FROM dbo.Category WHERE category_id=?", self.category)
            cur.execute("DELETE FROM dbo.Customer WHERE customer_id=?", self.customer)

    def stock(self):
        return app.query("SELECT stock FROM dbo.Product WHERE product_id=?", [self.pid])[0][0]

    def test_historical_price_and_completed_sale(self):
        oid = app.save_cart(self.customer, self.cart)
        app.execute("UPDATE dbo.Product SET price=60 WHERE product_id=?", [self.pid])
        self.assertEqual(app.query("SELECT total FROM dbo.order_totals WHERE order_id=?", [oid])[0][0], 100)
        app.change_order(oid, "Completed")
        with self.assertRaises(ValueError):
            app.change_order(oid)
        with self.assertRaises(ValueError):
            app.change_order(oid, "Cancelled")
        self.assertEqual(self.stock(), 8)

    def test_cancel_repeat_and_delete(self):
        oid = app.save_cart(self.customer, self.cart)
        app.change_order(oid, "Preparing")
        app.change_order(oid, "Cancelled")
        app.change_order(oid, "Cancelled")
        with self.assertRaises(ValueError):
            app.change_order(oid, "Preparing")
        app.change_order(oid)
        self.assertEqual(self.stock(), 10)

    def test_delete_reserved_order(self):
        oid = app.save_cart(self.customer, self.cart)
        app.change_order(oid)
        self.assertEqual(self.stock(), 10)

    def test_rollback_entire_order(self):
        self.cart[self.products[1]] = ("Tea", Decimal("50.00"), 11)
        with self.assertRaises(ValueError):
            app.save_cart(self.customer, self.cart)
        self.assertEqual(self.stock(), 10)
        self.assertFalse(app.query("SELECT order_id FROM dbo.OrderTable WHERE customer_id=?", [self.customer]))

    def test_changed_quote(self):
        app.execute("UPDATE dbo.Product SET price=51 WHERE product_id=?", [self.pid])
        with self.assertRaises(ValueError):
            app.save_cart(self.customer, self.cart)
        self.assertEqual(self.stock(), 10)
