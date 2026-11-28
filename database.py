"""SQLite connection management and the table definitions."""
import sqlite3
from contextlib import contextmanager

import config


class StorageError(Exception):
    """Any database problem, with a message that is safe to show the user."""


_CATEGORY_LIST = ", ".join(f"'{c}'" for c in config.CATEGORIES)

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS users (
    user_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT    NOT NULL,
    salt          TEXT    NOT NULL,
    role          TEXT    NOT NULL CHECK (role IN ('tindera', 'supervisor'))
);

CREATE TABLE IF NOT EXISTS menu_items (
    item_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    name     TEXT NOT NULL UNIQUE COLLATE NOCASE,
    category TEXT NOT NULL CHECK (category IN ({_CATEGORY_LIST})),
    price    REAL NOT NULL CHECK (price > 0)
);

CREATE TABLE IF NOT EXISTS orders (
    order_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(user_id),
    created_at TEXT    NOT NULL,
    status     TEXT    NOT NULL DEFAULT 'ok' CHECK (status IN ('ok', 'void'))
);

CREATE TABLE IF NOT EXISTS order_lines (
    line_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id   INTEGER NOT NULL REFERENCES orders(order_id) ON DELETE CASCADE,
    item_id    INTEGER REFERENCES menu_items(item_id) ON DELETE SET NULL,
    item_name  TEXT    NOT NULL,
    category   TEXT    NOT NULL,
    qty        INTEGER NOT NULL CHECK (qty > 0),
    unit_price REAL    NOT NULL CHECK (unit_price > 0),
    status     TEXT    NOT NULL DEFAULT 'ok' CHECK (status IN ('ok', 'void'))
);

CREATE TABLE IF NOT EXISTS audit_log (
    audit_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id    INTEGER NOT NULL REFERENCES orders(order_id) ON DELETE CASCADE,
    user_id     INTEGER NOT NULL REFERENCES users(user_id),
    changed_at  TEXT    NOT NULL,
    description TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_orders_created ON orders(created_at);
CREATE INDEX IF NOT EXISTS idx_lines_order    ON order_lines(order_id);
"""


class Database:
    """Owns one SQLite connection and hands out transactions."""

    def __init__(self, path=config.DB_PATH):
        self.path = str(path)
        self._conn = None

    @property
    def conn(self) -> sqlite3.Connection:
        if self._conn is None:
            try:
                self._conn = sqlite3.connect(self.path)
            except sqlite3.Error as error:
                raise StorageError(f"Could not open the database: {error}") from error
            self._conn.row_factory = sqlite3.Row
            self._conn.execute("PRAGMA foreign_keys = ON")  # off by default in SQLite
        return self._conn

    def initialize(self):
        try:
            self.conn.executescript(SCHEMA)
        except sqlite3.Error as error:
            raise StorageError(f"Could not create the tables: {error}") from error

    @contextmanager
    def transaction(self):
        """commit() when the block succeeds, rollback() when anything fails."""
        conn = self.conn
        try:
            yield conn
            conn.commit()
        except sqlite3.IntegrityError as error:
            conn.rollback()
            raise StorageError(f"The database rejected the data: {error}") from error
        except sqlite3.Error as error:
            conn.rollback()
            raise StorageError(f"Database error: {error}") from error
        except Exception:
            conn.rollback()  # our own errors (ValueError, ...) also undo the work
            raise

    def query(self, sql, params=()):
        """Run a SELECT and return all rows."""
        try:
            return self.conn.execute(sql, params).fetchall()
        except sqlite3.Error as error:
            raise StorageError(f"Database error: {error}") from error

    def close(self):
        if self._conn is not None:
            self._conn.close()
            self._conn = None
