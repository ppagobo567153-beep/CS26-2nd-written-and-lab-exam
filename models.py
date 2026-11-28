"""Domain classes (the OOP layer). No GUI code and no SQL in this file."""
from __future__ import annotations

import math
from datetime import datetime

import config


# ---------------------------------------------------------------- exceptions
class ValidationError(ValueError):
    """Input that breaks a business rule (bad price, empty name, ...)."""


class AuthenticationError(Exception):
    """Wrong username or password."""


class NotFoundError(LookupError):
    """A record that was asked for does not exist."""


class PermissionDenied(PermissionError):
    """The logged-in user is not allowed to do this."""


# ---------------------------------------------------------------- validation
def clean_name(raw) -> str:
    name = " ".join(str(raw).split())  # trims and collapses repeated spaces
    if not name:
        raise ValidationError("Item name is required.")
    if len(name) > config.MAX_NAME_LENGTH:
        raise ValidationError(f"Item name must be at most {config.MAX_NAME_LENGTH} characters.")
    if not any(ch.isalpha() for ch in name):
        raise ValidationError("Item name must contain at least one letter.")
    return name


def clean_price(raw) -> float:
    try:
        price = float(str(raw).strip())
    except ValueError:
        raise ValidationError("Price must be a number greater than 0.") from None
    if not math.isfinite(price) or price <= 0:
        raise ValidationError("Price must be a number greater than 0.")
    return round(price, 2)


def clean_qty(raw) -> int:
    try:
        qty = int(str(raw).strip())
    except ValueError:
        raise ValidationError("Quantity must be a whole number, 1 or more.") from None
    if qty < 1 or qty > config.MAX_QTY:
        raise ValidationError(f"Quantity must be between 1 and {config.MAX_QTY}.")
    return qty


# ---------------------------------------------------------------- menu items
class MenuItem:
    """Something the cafeteria sells. Subclasses are the four categories.

    Attributes are kept in "private" names (_name, _price) and exposed through
    properties, so every change goes through the validation functions above.
    """

    CATEGORY = "General"
    _registry: dict[str, type] = {}

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        MenuItem._registry[cls.CATEGORY] = cls  # each subclass registers itself

    def __init__(self, name, price, item_id=None):
        self._item_id = item_id
        self._name = clean_name(name)
        self._price = clean_price(price)

    @classmethod
    def create(cls, category: str, name, price, item_id=None) -> "MenuItem":
        """Factory: build the right subclass for a category name."""
        try:
            kind = cls._registry[category]
        except KeyError:
            raise ValidationError(f"Unknown category: {category!r}.") from None
        return kind(name, price, item_id)

    @property
    def item_id(self):
        return self._item_id

    @item_id.setter
    def item_id(self, value):
        self._item_id = value

    @property
    def name(self) -> str:
        return self._name

    @name.setter
    def name(self, value):
        self._name = clean_name(value)

    @property
    def price(self) -> float:
        return self._price

    @price.setter
    def price(self, value):
        self._price = clean_price(value)

    @property
    def category(self) -> str:
        return self.CATEGORY

    def display_label(self) -> str:
        """Text shown in the item list. Subclasses may override it."""
        return f"{self._name} - {self._price:.2f}"

    def __repr__(self):
        return f"{type(self).__name__}({self._name!r}, {self._price:.2f})"


class BundleItem(MenuItem):
    CATEGORY = "Bundle"

    def display_label(self) -> str:  # polymorphism: a bundle says so
        return f"{self._name} (bundle) - {self._price:.2f}"


class StandaloneItem(MenuItem):
    CATEGORY = "Standalone"


class BeverageItem(MenuItem):
    CATEGORY = "Beverage"

    def display_label(self) -> str:  # polymorphism: a drink says so
        return f"{self._name} (drink) - {self._price:.2f}"


class SnackItem(MenuItem):
    CATEGORY = "Snack"


# ---------------------------------------------------------------- orders
class OrderLine:
    """One item and quantity inside an order. The price is a snapshot, so a
    later menu price change never rewrites a past sale."""

    def __init__(self, category, item_name, qty, unit_price,
                 line_id=None, status="ok", item_id=None):
        self.line_id = line_id
        self.item_id = item_id
        self.status = status
        self.category = category
        self._item_name = clean_name(item_name)
        self._qty = clean_qty(qty)
        self._unit_price = clean_price(unit_price)

    @property
    def item_name(self) -> str:
        return self._item_name

    @item_name.setter
    def item_name(self, value):
        self._item_name = clean_name(value)

    @property
    def qty(self) -> int:
        return self._qty

    @qty.setter
    def qty(self, value):
        self._qty = clean_qty(value)

    @property
    def unit_price(self) -> float:
        return self._unit_price

    @unit_price.setter
    def unit_price(self, value):
        self._unit_price = clean_price(value)

    @property
    def total(self) -> float:
        return round(self._qty * self._unit_price, 2)

    @property
    def is_active(self) -> bool:
        return self.status == "ok"

    def copy(self) -> "OrderLine":
        return OrderLine(self.category, self._item_name, self._qty, self._unit_price,
                         self.line_id, self.status, self.item_id)

    def summary(self) -> str:
        return f"{self._item_name} x{self._qty} = {self.total:.2f}"

    def __repr__(self):
        return f"OrderLine({self._item_name!r}, qty={self._qty}, price={self._unit_price:.2f})"


class Order:
    """A customer's order: the cart before saving, a saved order afterwards."""

    def __init__(self, user_id, tindera_name, order_id=None, created_at=None,
                 status="ok", lines=None):
        self.user_id = user_id
        self.tindera_name = tindera_name
        self.order_id = order_id
        self.created_at = created_at or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.status = status
        self._lines: list[OrderLine] = list(lines or [])

    @property
    def lines(self) -> tuple:
        """Read-only view. Changes must go through the methods below."""
        return tuple(self._lines)

    @property
    def active_lines(self) -> list:
        return [line for line in self._lines if line.is_active]

    @property
    def total(self) -> float:
        return round(sum(line.total for line in self.active_lines), 2)

    def add_item(self, item: MenuItem, qty) -> OrderLine:
        """Add an item. The same item again increases the existing line."""
        qty = clean_qty(qty)
        for line in self._lines:
            if line.is_active and line.item_name.lower() == item.name.lower():
                line.qty = line.qty + qty
                return line
        line = OrderLine(item.category, item.name, qty, item.price, item_id=item.item_id)
        self._lines.append(line)
        return line

    def remove_line(self, index: int):
        del self._lines[index]

    def replace_active_lines(self, new_lines):
        """Used by the edit window: the given lines become the order's lines."""
        self._lines = list(new_lines)

    def is_empty(self) -> bool:
        return not self.active_lines

    def __repr__(self):
        return f"Order(id={self.order_id}, by={self.tindera_name!r}, lines={len(self._lines)})"


# ---------------------------------------------------------------- users
class User:
    """Base class for people who log in."""

    ROLE = "user"

    def __init__(self, user_id, username):
        self._user_id = user_id
        self._username = username

    @property
    def user_id(self):
        return self._user_id

    @property
    def username(self):
        return self._username

    def can_edit(self, order: Order) -> bool:
        return False

    def __repr__(self):
        return f"{type(self).__name__}({self._username!r})"


class Tindera(User):
    ROLE = "tindera"

    def can_edit(self, order: Order) -> bool:  # only their own orders
        return order.user_id == self.user_id


class Supervisor(User):
    ROLE = "supervisor"

    def can_edit(self, order: Order) -> bool:  # any order
        return True


def user_from_role(role: str, user_id, username) -> User:
    kinds = {Tindera.ROLE: Tindera, Supervisor.ROLE: Supervisor}
    try:
        return kinds[role](user_id, username)
    except KeyError:
        raise ValidationError(f"Unknown role: {role!r}.") from None
