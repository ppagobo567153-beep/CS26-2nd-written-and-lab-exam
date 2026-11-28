"""Repositories: the only place that contains SQL. Every query is parameterized."""
import hashlib
import hmac
import os
from datetime import datetime

import config
from database import Database, StorageError
from models import (MenuItem, NotFoundError, Order, OrderLine, ValidationError,
                    clean_name, user_from_role)

HASH_ROUNDS = 100_000


def _hash_password(password: str, salt_hex: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                               bytes.fromhex(salt_hex), HASH_ROUNDS).hex()


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


# ---------------------------------------------------------------- users
class UserRepository:
    def __init__(self, db: Database):
        self.db = db

    def add(self, username, password, role):
        username = clean_name(username)
        if not password:
            raise ValidationError("Password is required.")
        salt = os.urandom(16).hex()
        with self.db.transaction() as cx:
            cur = cx.execute(
                "INSERT INTO users (username, password_hash, salt, role) VALUES (?, ?, ?, ?)",
                (username, _hash_password(password, salt), salt, role))
        return user_from_role(role, cur.lastrowid, username)

    def authenticate(self, username, password):
        """Return the User when the credentials match, otherwise None."""
        rows = self.db.query("SELECT * FROM users WHERE username = ?", (username.strip(),))
        if not rows:
            return None
        row = rows[0]
        attempt = _hash_password(password, row["salt"])
        if not hmac.compare_digest(attempt, row["password_hash"]):
            return None
        return user_from_role(row["role"], row["user_id"], row["username"])

    def count(self) -> int:
        return self.db.query("SELECT COUNT(*) AS n FROM users")[0]["n"]

    def seed_demo_users(self):
        if self.count() == 0:
            for username, password, role in config.DEMO_USERS:
                self.add(username, password, role)


# ---------------------------------------------------------------- menu
class MenuRepository:
    def __init__(self, db: Database):
        self.db = db

    @staticmethod
    def _to_item(row) -> MenuItem:
        return MenuItem.create(row["category"], row["name"], row["price"], row["item_id"])

    def create(self, item: MenuItem) -> MenuItem:
        with self.db.transaction() as cx:
            cur = cx.execute("INSERT INTO menu_items (name, category, price) VALUES (?, ?, ?)",
                             (item.name, item.category, item.price))
        item.item_id = cur.lastrowid
        return item

    def get_all(self) -> list:
        rows = self.db.query("SELECT * FROM menu_items ORDER BY category, name")
        return [self._to_item(r) for r in rows]

    def get_by_category(self, category) -> list:
        rows = self.db.query("SELECT * FROM menu_items WHERE category = ? ORDER BY name",
                             (category,))
        return [self._to_item(r) for r in rows]

    def find_by_name(self, name):
        rows = self.db.query("SELECT * FROM menu_items WHERE name = ?", (name.strip(),))
        return self._to_item(rows[0]) if rows else None

    def update(self, item: MenuItem):
        with self.db.transaction() as cx:
            cur = cx.execute("UPDATE menu_items SET name = ?, category = ?, price = ? "
                             "WHERE item_id = ?",
                             (item.name, item.category, item.price, item.item_id))
            if cur.rowcount == 0:
                raise NotFoundError("That menu item no longer exists.")

    def delete(self, item_id: int):
        with self.db.transaction() as cx:
            cur = cx.execute("DELETE FROM menu_items WHERE item_id = ?", (item_id,))
            if cur.rowcount == 0:
                raise NotFoundError("That menu item no longer exists.")

    def count(self) -> int:
        return self.db.query("SELECT COUNT(*) AS n FROM menu_items")[0]["n"]

    def seed_sample_menu(self):
        if self.count() == 0:
            for category, name, price in config.SAMPLE_MENU:
                self.create(MenuItem.create(category, name, price))


# ---------------------------------------------------------------- orders
class OrderRepository:
    def __init__(self, db: Database):
        self.db = db

    def create(self, order: Order) -> int:
        """Save the order and all of its lines in ONE transaction."""
        with self.db.transaction() as cx:
            cur = cx.execute("INSERT INTO orders (user_id, created_at) VALUES (?, ?)",
                             (order.user_id, order.created_at))
            order_id = cur.lastrowid
            cx.executemany(
                "INSERT INTO order_lines (order_id, item_id, item_name, category, qty, unit_price) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                [(order_id, l.item_id, l.item_name, l.category, l.qty, l.unit_price)
                 for l in order.active_lines])
        order.order_id = order_id
        return order_id

    def get(self, order_id: int) -> Order:
        rows = self.db.query(
            "SELECT o.order_id, o.user_id, o.created_at, o.status, u.username "
            "FROM orders o JOIN users u ON u.user_id = o.user_id WHERE o.order_id = ?",
            (order_id,))
        if not rows:
            raise NotFoundError(f"Order #{order_id} was not found.")
        head = rows[0]
        lines = [OrderLine(r["category"], r["item_name"], r["qty"], r["unit_price"],
                           r["line_id"], r["status"], r["item_id"])
                 for r in self.db.query(
                     "SELECT * FROM order_lines WHERE order_id = ? ORDER BY line_id", (order_id,))]
        return Order(head["user_id"], head["username"], head["order_id"],
                     head["created_at"], head["status"], lines)

    def update(self, order: Order, editor_id: int, description: str):
        """Make the saved order match `order`. Nothing is erased: lines that are
        no longer present are marked 'void', and the change goes to audit_log."""
        with self.db.transaction() as cx:
            saved = {r["line_id"] for r in cx.execute(
                "SELECT line_id FROM order_lines WHERE order_id = ? AND status = 'ok'",
                (order.order_id,))}
            if not saved:
                raise NotFoundError(f"Order #{order.order_id} has no active lines.")
            kept = set()
            for line in order.active_lines:
                if line.line_id is None:
                    cx.execute(
                        "INSERT INTO order_lines (order_id, item_id, item_name, category, "
                        "qty, unit_price) VALUES (?, ?, ?, ?, ?, ?)",
                        (order.order_id, line.item_id, line.item_name, line.category,
                         line.qty, line.unit_price))
                    continue
                if line.line_id not in saved:
                    raise StorageError("That order changed. Close the window and try again.")
                cx.execute(
                    "UPDATE order_lines SET item_id = ?, item_name = ?, category = ?, "
                    "qty = ?, unit_price = ? WHERE line_id = ? AND order_id = ?",
                    (line.item_id, line.item_name, line.category, line.qty,
                     line.unit_price, line.line_id, order.order_id))
                kept.add(line.line_id)
            for line_id in saved - kept:
                cx.execute("UPDATE order_lines SET status = 'void' WHERE line_id = ?", (line_id,))
            new_status = "ok" if order.active_lines else "void"
            cx.execute("UPDATE orders SET status = ? WHERE order_id = ?",
                       (new_status, order.order_id))
            cx.execute("INSERT INTO audit_log (order_id, user_id, changed_at, description) "
                       "VALUES (?, ?, ?, ?)", (order.order_id, editor_id, _now(), description))
        order.status = new_status

    def audit_trail(self, order_id: int) -> list:
        return self.db.query(
            "SELECT a.changed_at, u.username, a.description FROM audit_log a "
            "JOIN users u ON u.user_id = a.user_id WHERE a.order_id = ? ORDER BY a.audit_id",
            (order_id,))

    _DAY_SQL = (
        "SELECT o.order_id, o.user_id, time(o.created_at) AS time, u.username AS tindera, "
        "l.item_name, l.qty, l.unit_price AS price, ROUND(l.qty * l.unit_price, 2) AS total, "
        "(SELECT COUNT(*) FROM audit_log a WHERE a.order_id = o.order_id) AS edits "
        "FROM order_lines l JOIN orders o ON o.order_id = l.order_id "
        "JOIN users u ON u.user_id = o.user_id "
        "WHERE date(o.created_at) = ? AND l.status = 'ok' AND o.status = 'ok' ")

    def day_lines(self, on_date: str) -> list:
        return self.db.query(self._DAY_SQL + "ORDER BY o.order_id, l.line_id", (on_date,))

    def recent_lines(self, on_date: str, limit: int = 8) -> list:
        return self.db.query(self._DAY_SQL + "ORDER BY o.order_id DESC, l.line_id DESC LIMIT ?",
                             (on_date, limit))

    def tally(self, on_date: str) -> list:
        return self.db.query(
            "SELECT l.item_name, SUM(l.qty) AS qty, ROUND(SUM(l.qty * l.unit_price), 2) AS sales "
            "FROM order_lines l JOIN orders o ON o.order_id = l.order_id "
            "WHERE date(o.created_at) = ? AND l.status = 'ok' AND o.status = 'ok' "
            "GROUP BY l.item_name ORDER BY l.item_name", (on_date,))
