"""Business logic. The GUI calls these classes; they call the repositories."""
from dataclasses import dataclass

from database import Database
from models import (AuthenticationError, MenuItem, Order, PermissionDenied,
                    ValidationError, User)
from repositories import MenuRepository, OrderRepository, UserRepository, today


class AuthService:
    def __init__(self, users: UserRepository):
        self._users = users

    def login(self, username: str, password: str) -> User:
        user = self._users.authenticate(username, password) if username.strip() else None
        if user is None:
            raise AuthenticationError("Wrong username or password.")
        return user


class MenuService:
    def __init__(self, menu: MenuRepository):
        self._menu = menu

    def list_items(self):
        return self._menu.get_all()

    def items_in(self, category):
        return self._menu.get_by_category(category)

    def find(self, name):
        return self._menu.find_by_name(name)

    def save_item(self, category, name, price) -> str:
        """Add a new item, or update it when the name already exists."""
        item = MenuItem.create(category, name, price)  # validates everything first
        existing = self._menu.find_by_name(item.name)
        if existing is None:
            self._menu.create(item)
            return "added"
        item.item_id = existing.item_id
        self._menu.update(item)
        return "updated"

    def remove_item(self, item_id: int):
        self._menu.delete(item_id)


@dataclass
class DaySummary:
    rows: list          # every active line sold on the day
    per_item: list      # (item name, quantity, sales)
    total_qty: int
    total_sales: float


class OrderService:
    def __init__(self, orders: OrderRepository):
        self._orders = orders

    def start_order(self, user: User) -> Order:
        return Order(user.user_id, user.username)

    def submit(self, order: Order) -> int:
        if order.is_empty():
            raise ValidationError("The summary is empty.")
        return self._orders.create(order)

    def get_order(self, order_id: int) -> Order:
        return self._orders.get(order_id)

    def recent(self, limit: int = 8, on_date: str | None = None):
        return self._orders.recent_lines(on_date or today(), limit)

    def edit_order(self, user: User, order_id: int, new_lines) -> Order:
        order = self._orders.get(order_id)
        if not user.can_edit(order):   # polymorphic: Tindera and Supervisor differ
            raise PermissionDenied("You can only edit your own orders.")
        if order.status == "void":
            raise ValidationError("This order was already voided.")
        description = self._describe_changes(order.active_lines, new_lines, user.username)
        order.replace_active_lines(new_lines)
        self._orders.update(order, user.user_id, description)
        return order

    @staticmethod
    def _describe_changes(old_lines, new_lines, editor) -> str:
        old = {line.line_id: line for line in old_lines}
        parts, seen = [], set()
        for line in new_lines:
            if line.line_id is None:
                parts.append(f"added {line.item_name} x{line.qty}")
                continue
            seen.add(line.line_id)
            before = old.get(line.line_id)
            if before is None:
                continue
            changes = []
            if before.item_name != line.item_name:
                changes.append(f"item {before.item_name} -> {line.item_name}")
            if before.qty != line.qty:
                changes.append(f"qty {before.qty} -> {line.qty}")
            if before.unit_price != line.unit_price:
                changes.append(f"price {before.unit_price:.2f} -> {line.unit_price:.2f}")
            if changes:
                parts.append(f"edited {before.item_name}: " + ", ".join(changes))
        for line_id, line in old.items():
            if line_id not in seen:
                parts.append(f"removed {line.item_name}")
        return f"{editor}: " + ("; ".join(parts) if parts else "saved with no changes")

    def audit_trail(self, order_id: int):
        return self._orders.audit_trail(order_id)


class ReportService:
    def __init__(self, orders: OrderRepository):
        self._orders = orders

    def end_of_day(self, on_date: str | None = None) -> DaySummary:
        day = on_date or today()
        rows = self._orders.day_lines(day)
        per_item = [(r["item_name"], r["qty"], r["sales"]) for r in self._orders.tally(day)]
        return DaySummary(rows, per_item,
                          sum(q for _, q, _ in per_item),
                          round(sum(s for _, _, s in per_item), 2))


class Services:
    """Builds every repository and service once, from one Database."""

    def __init__(self, db: Database):
        self.db = db
        users, menu, orders = UserRepository(db), MenuRepository(db), OrderRepository(db)
        self.users, self.menu_repo = users, menu
        self.auth = AuthService(users)
        self.menu = MenuService(menu)
        self.orders = OrderService(orders)
        self.reports = ReportService(orders)

    def prepare(self, with_demo_data: bool = True):
        self.db.initialize()
        if with_demo_data:
            self.users.seed_demo_users()
            self.menu_repo.seed_sample_menu()
