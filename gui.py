"""PyQt6 screens. Every slot catches the application's exceptions and shows
them in a message box, so a bad input never crashes the window."""
from datetime import datetime

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QFormLayout,
                             QFrame, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView,
                             QLabel, QLineEdit, QListWidget, QMainWindow, QMessageBox,
                             QPushButton, QSpinBox, QStackedWidget, QTableWidget,
                             QTableWidgetItem, QVBoxLayout, QWidget)

import config
from database import StorageError
from models import (AuthenticationError, NotFoundError, OrderLine, PermissionDenied,
                    ValidationError, clean_price, clean_qty)
from services import Services

STYLE = """
QWidget { background: #f3f4f6; color: #1f2328; font-size: 13px; }
QGroupBox { border: 1px solid #8a9099; border-radius: 4px; margin-top: 10px; padding: 8px; font-weight: bold; }
QGroupBox::title { subcontrol-origin: margin; left: 8px; padding: 0 4px; }
QPushButton { background: #ffffff; border: 1px solid #8a9099; border-radius: 4px; padding: 6px 12px; }
QPushButton:hover { background: #e8f0fe; }
QPushButton { color: #1f2328; }
QPushButton:disabled { color: #9aa0a6; }
QLineEdit, QComboBox, QSpinBox, QListWidget, QTableWidget { background: white; border: 1px solid #8a9099; padding: 3px; }
QHeaderView::section { background: #dfe3e8; border: 1px solid #8a9099; padding: 4px; font-weight: bold; }
QTableWidget { alternate-background-color: #eef2f7; selection-background-color: #2563eb; selection-color: white; }
QListWidget::item:selected { background: #2563eb; color: white; }
QLabel#title { font-size: 20px; font-weight: bold; background: transparent; color: #1f2328; }
QLabel { background: transparent; color: #1f2328; }
"""


# ---------------------------------------------------------------- helpers
def show_message(parent, icon, title, text):
    QMessageBox(icon, title, text, QMessageBox.StandardButton.Ok, parent).exec()


def warn(parent, title, text):
    show_message(parent, QMessageBox.Icon.Warning, title, text)


def error(parent, title, text):
    show_message(parent, QMessageBox.Icon.Critical, title, text)


def ask_yes_no(parent, title, text) -> bool:
    box = QMessageBox(QMessageBox.Icon.Question, title, text,
                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, parent)
    return box.exec() == QMessageBox.StandardButton.Yes.value


def make_table(headers, parent=None, height=None) -> QTableWidget:
    table = QTableWidget(0, len(headers), parent)
    table.setHorizontalHeaderLabels(headers)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setAlternatingRowColors(True)
    table.verticalHeader().setVisible(False)
    table.horizontalHeader().setStretchLastSection(True)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    if height:
        table.setMinimumHeight(height)
    return table


def fill_table(table: QTableWidget, rows):
    table.setRowCount(0)
    for row in rows:
        r = table.rowCount()
        table.insertRow(r)
        for c, value in enumerate(row):
            cell = QTableWidgetItem(str(value))
            if c == 0:
                cell.setData(Qt.ItemDataRole.UserRole, None)
            table.setItem(r, c, cell)


# ---------------------------------------------------------------- login
class LoginPage(QWidget):
    loggedIn = pyqtSignal(object)  # emits the User object

    def __init__(self, services: Services):
        super().__init__()
        self.services = services
        box = QGroupBox()
        form = QFormLayout(box)
        title = QLabel("LOGIN")
        title.setObjectName("title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.username = QLineEdit()
        self.username.setPlaceholderText("Username")
        self.password = QLineEdit()
        self.password.setPlaceholderText("Password")
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.login_button = QPushButton("Login")
        form.addRow(title)
        form.addRow("Username", self.username)
        form.addRow("Password", self.password)
        form.addRow(self.login_button)
        box.setFixedWidth(340)
        outer = QVBoxLayout(self)
        outer.addStretch(1)
        outer.addWidget(box, alignment=Qt.AlignmentFlag.AlignCenter)
        outer.addStretch(2)
        # signals -> slots
        self.login_button.clicked.connect(self.try_login)
        self.password.returnPressed.connect(self.try_login)

    def reset(self):
        self.username.clear()
        self.password.clear()
        self.username.setFocus()

    def try_login(self):
        try:
            user = self.services.auth.login(self.username.text(), self.password.text())
        except AuthenticationError as problem:
            warn(self, "Login failed", str(problem))
            self.password.clear()
            return
        except StorageError as problem:
            error(self, "Database error", str(problem))
            return
        self.loggedIn.emit(user)


# ---------------------------------------------------------------- menu setup
class MenuSetupPage(QWidget):
    startRequested = pyqtSignal()

    def __init__(self, services: Services):
        super().__init__()
        self.services = services
        self.items = []  # MenuItem objects, same order as the table rows

        title = QLabel("Daily menu & price setup")
        title.setObjectName("title")
        self.date_label = QLabel(datetime.now().strftime("%A, %B %d, %Y"))

        box = QGroupBox("Menu")
        self.table = make_table(["Category", "Item", "Price"], height=220)
        QVBoxLayout(box).addWidget(self.table)

        form_box = QGroupBox("Add an item or change a price")
        grid = QGridLayout(form_box)
        self.category = QComboBox()
        self.category.addItems(config.CATEGORIES)
        self.name = QLineEdit()
        self.name.setPlaceholderText("Item name")
        self.price = QLineEdit()
        self.price.setPlaceholderText("Price")
        self.save_button = QPushButton("Add / Update")
        self.remove_button = QPushButton("Remove selected")
        grid.addWidget(self.category, 0, 0)
        grid.addWidget(self.name, 0, 1)
        grid.addWidget(self.price, 0, 2)
        grid.addWidget(self.save_button, 0, 3)
        grid.addWidget(self.remove_button, 0, 4)
        grid.addWidget(QLabel("Select a row to change its price."), 1, 0, 1, 5)
        grid.setColumnStretch(1, 1)

        self.status = QLabel("")
        self.start_button = QPushButton("Start logging")

        layout = QVBoxLayout(self)
        layout.addWidget(title, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self.date_label, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(box, 1)
        layout.addWidget(form_box)
        layout.addWidget(self.status)
        layout.addWidget(self.start_button, alignment=Qt.AlignmentFlag.AlignHCenter)

        self.table.itemSelectionChanged.connect(self.fill_form)
        self.save_button.clicked.connect(self.save_item)
        self.remove_button.clicked.connect(self.remove_item)
        self.start_button.clicked.connect(self.start)

    def refresh(self):
        try:
            self.items = self.services.menu.list_items()
        except StorageError as problem:
            error(self, "Database error", str(problem))
            return
        fill_table(self.table, [(i.category, i.name, f"{i.price:.2f}") for i in self.items])

    def fill_form(self):
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return
        item = self.items[rows[0].row()]
        self.category.setCurrentText(item.category)
        self.name.setText(item.name)
        self.price.setText(f"{item.price:.2f}")

    def save_item(self):
        try:
            result = self.services.menu.save_item(
                self.category.currentText(), self.name.text(), self.price.text())
        except ValidationError as problem:
            warn(self, "Invalid input", str(problem))
            return
        except StorageError as problem:
            error(self, "Could not save", str(problem))
            return
        self.status.setText(f"Item {result}: {self.name.text().strip()}")
        self.refresh()

    def remove_item(self):
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            warn(self, "No item selected", "Click a row in the menu first.")
            return
        item = self.items[rows[0].row()]
        if not ask_yes_no(self, "Sure?", f"Remove '{item.name}' from the menu?"):
            return
        try:
            self.services.menu.remove_item(item.item_id)
        except (NotFoundError, StorageError) as problem:
            error(self, "Could not remove", str(problem))
            return
        self.status.setText(f"Item removed: {item.name}")
        self.refresh()

    def start(self):
        if not self.items:
            warn(self, "Empty menu", "Add at least one item first.")
            return
        self.startRequested.emit()


# ---------------------------------------------------------------- main page
class MainPage(QWidget):
    menuSetupRequested = pyqtSignal()
    logoutRequested = pyqtSignal()

    def __init__(self, services: Services):
        super().__init__()
        self.services = services
        self.user = None
        self.cart = None
        self.qty = 1
        self.shown_items = []

        # left: categories
        left = QGroupBox("Categories")
        self.categories = QListWidget()
        self.categories.addItems(config.CATEGORIES)
        QVBoxLayout(left).addWidget(self.categories)
        left.setFixedWidth(150)

        # middle: items, quantity, log item
        middle = QGroupBox("Item")
        self.item_list = QListWidget()
        self.price_label = QLabel("Price: -")
        self.minus = QPushButton("-")
        self.plus = QPushButton("+")
        for b in (self.minus, self.plus):
            b.setFixedWidth(36)
        self.qty_label = QLabel("1")
        self.qty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.qty_label.setFixedWidth(50)
        qty_row = QHBoxLayout()
        qty_row.addStretch(1)
        qty_row.addWidget(self.minus)
        qty_row.addWidget(self.qty_label)
        qty_row.addWidget(self.plus)
        qty_row.addStretch(1)
        self.log_button = QPushButton("Log item")
        mv = QVBoxLayout(middle)
        mv.addWidget(self.item_list, 1)
        mv.addWidget(self.price_label, alignment=Qt.AlignmentFlag.AlignHCenter)
        mv.addLayout(qty_row)
        mv.addWidget(self.log_button)

        # right: summary (the cart)
        self.right = QGroupBox("Tindera")
        self.summary = QListWidget()
        self.order_total = QLabel("Order total: 0.00")
        self.remove_button = QPushButton("Remove selected")
        self.submit_button = QPushButton("Submit")
        rb = QHBoxLayout()
        rb.addWidget(self.remove_button)
        rb.addWidget(self.submit_button)
        rv = QVBoxLayout(self.right)
        rv.addWidget(QLabel("Summary"))
        rv.addWidget(self.summary, 1)
        rv.addWidget(self.order_total, alignment=Qt.AlignmentFlag.AlignHCenter)
        rv.addLayout(rb)

        top = QHBoxLayout()
        top.addWidget(left)
        top.addWidget(middle, 1)
        top.addWidget(self.right, 1)

        # bottom: recent logs and actions
        bottom = QGroupBox("Recent logs - select a row, then press Edit order")
        self.recent = make_table(["ID", "Time", "Tindera", "Item", "Qty", "Price", "Total", "Note"],
                                 height=170)
        side = QVBoxLayout()
        self.edit_button = QPushButton("Edit order")
        self.eod_button = QPushButton("End of the day")
        self.menu_button = QPushButton("Menu setup")
        self.logout_button = QPushButton("Log out")
        for b in (self.edit_button, self.eod_button, self.menu_button, self.logout_button):
            side.addWidget(b)
        side.addStretch(1)
        bh = QHBoxLayout(bottom)
        bh.addWidget(self.recent, 1)
        bh.addLayout(side)

        layout = QVBoxLayout(self)
        layout.addLayout(top, 1)
        layout.addWidget(bottom)

        # signals -> slots
        self.categories.currentRowChanged.connect(self.on_category)
        self.item_list.currentRowChanged.connect(self.on_item)
        self.minus.clicked.connect(lambda: self.change_qty(-1))
        self.plus.clicked.connect(lambda: self.change_qty(1))
        self.log_button.clicked.connect(self.log_item)
        self.remove_button.clicked.connect(self.remove_from_cart)
        self.submit_button.clicked.connect(self.submit)
        self.edit_button.clicked.connect(self.edit_order)
        self.eod_button.clicked.connect(self.end_of_day)
        self.menu_button.clicked.connect(self.menuSetupRequested.emit)
        self.logout_button.clicked.connect(self.logoutRequested.emit)

    # -- lifecycle
    def set_user(self, user):
        self.user = user
        self.right.setTitle(f"Tindera: {user.username}")
        self.cart = self.services.orders.start_order(user)
        self.qty = 1
        self.qty_label.setText("1")
        self.item_list.clear()
        self.price_label.setText("Price: -")
        self.categories.setCurrentRow(-1)
        self.refresh_cart()
        self.refresh_recent()

    # -- picking items
    def on_category(self, row):
        self.item_list.clear()
        self.shown_items = []
        self.price_label.setText("Price: -")
        if row < 0:
            return
        try:
            self.shown_items = self.services.menu.items_in(config.CATEGORIES[row])
        except StorageError as problem:
            error(self, "Database error", str(problem))
            return
        for item in self.shown_items:
            self.item_list.addItem(item.display_label())  # polymorphic call

    def on_item(self, row):
        if 0 <= row < len(self.shown_items):
            self.price_label.setText(f"Price: {self.shown_items[row].price:.2f}")

    def change_qty(self, step):
        self.qty = max(1, min(config.MAX_QTY, self.qty + step))
        self.qty_label.setText(str(self.qty))

    # -- cart
    def log_item(self):
        row = self.item_list.currentRow()
        if row < 0:
            warn(self, "No item", "Pick an item first.")
            return
        try:
            self.cart.add_item(self.shown_items[row], self.qty)
        except ValidationError as problem:
            warn(self, "Invalid quantity", str(problem))
            return
        self.qty = 1
        self.qty_label.setText("1")
        self.refresh_cart()

    def remove_from_cart(self):
        row = self.summary.currentRow()
        if row >= 0:
            self.cart.remove_line(row)
            self.refresh_cart()

    def refresh_cart(self):
        self.summary.clear()
        for line in self.cart.lines:
            self.summary.addItem(line.summary())
        self.order_total.setText(f"Order total: {self.cart.total:.2f}")

    def submit(self):
        if self.cart.is_empty():
            warn(self, "Empty order", "The summary is empty.")
            return
        text = ("\n".join(l.summary() for l in self.cart.lines)
                + f"\n\nOrder total: {self.cart.total:.2f}\n\nSave this order?")
        if not ask_yes_no(self, "Sure?", text):
            return
        try:
            self.services.orders.submit(self.cart)
        except (ValidationError, StorageError) as problem:
            error(self, "Could not save", str(problem))
            return
        self.cart = self.services.orders.start_order(self.user)
        self.refresh_cart()
        self.refresh_recent()

    # -- recent logs
    def refresh_recent(self):
        try:
            rows = self.services.orders.recent(8)
        except StorageError as problem:
            error(self, "Database error", str(problem))
            return
        self.recent_order_ids = [r["order_id"] for r in rows]
        fill_table(self.recent, [(r["order_id"], r["time"], r["tindera"], r["item_name"],
                                  r["qty"], f"{r['price']:.2f}", f"{r['total']:.2f}",
                                  "edited" if r["edits"] else "") for r in rows])

    def edit_order(self):
        selected = self.recent.selectionModel().selectedRows()
        if not selected:
            warn(self, "No order selected", "Click a row in Recent logs first.")
            return
        order_id = self.recent_order_ids[selected[0].row()]
        dialog = EditOrderDialog(self.services, self.user, order_id, self)
        if dialog.load_ok:
            dialog.exec()
        self.refresh_recent()

    def end_of_day(self):
        try:
            EndOfDayDialog(self.services, self).exec()
        except StorageError as problem:
            error(self, "Database error", str(problem))


# ---------------------------------------------------------------- end of day
class EndOfDayDialog(QDialog):
    def __init__(self, services: Services, parent=None):
        super().__init__(parent)
        self.setWindowTitle("End of the day")
        self.resize(1000, 520)
        summary = services.reports.end_of_day()
        title = QLabel("End of the day - " + datetime.now().strftime("%A, %B %d, %Y"))
        title.setObjectName("title")
        box = QGroupBox("All logs today")
        self.table = make_table(["ID", "Time", "Tindera", "Item", "Price", "Quantity",
                                 "Total price", "Note"])
        fill_table(self.table, [(r["order_id"], r["time"], r["tindera"], r["item_name"],
                                 f"{r['price']:.2f}", r["qty"], f"{r['total']:.2f}",
                                 "edited" if r["edits"] else "") for r in summary.rows])
        QVBoxLayout(box).addWidget(self.table)
        tally = ", ".join(f"{name}: {qty}" for name, qty, _ in summary.per_item) or "nothing logged"
        self.tally_label = QLabel(f"Tally: {tally}")
        self.total_label = QLabel(f"Total items sold: {summary.total_qty}     "
                                  f"Total sales: {summary.total_sales:.2f}")
        self.total_label.setStyleSheet("font-weight: bold; font-size: 15px;")
        layout = QVBoxLayout(self)
        layout.addWidget(title)
        layout.addWidget(box, 1)
        layout.addWidget(self.tally_label)
        layout.addWidget(self.total_label)


# ---------------------------------------------------------------- edit order
class EditOrderDialog(QDialog):
    """Change any part of a saved order. Edits are saved in one transaction."""

    def __init__(self, services: Services, user, order_id: int, parent=None):
        super().__init__(parent)
        self.services, self.user, self.order_id = services, user, order_id
        self.load_ok = False
        try:
            order = services.orders.get_order(order_id)
            self.menu_items = services.menu.list_items()
        except (NotFoundError, StorageError) as problem:
            error(parent, "Could not open order", str(problem))
            return
        if not user.can_edit(order):
            warn(parent, "Not allowed", "You can only edit your own orders.")
            return
        self.load_ok = True
        self.lines = [line.copy() for line in order.active_lines]  # working copy

        self.setWindowTitle(f"Edit order #{order_id}")
        self.resize(760, 560)
        title = QLabel(f"Edit order #{order_id}")
        title.setObjectName("title")
        info = QLabel(f"Logged {order.created_at} by {order.tindera_name}")

        box = QGroupBox("Items in this order")
        self.table = make_table(["Item", "Category", "Quantity", "Price", "Total"], height=160)
        QVBoxLayout(box).addWidget(self.table)

        form_box = QGroupBox("Item details (select a line above to change it)")
        grid = QGridLayout(form_box)
        self.item = QComboBox()
        self.item.setEditable(True)
        self.item.addItems([m.name for m in self.menu_items])
        self.category = QComboBox()
        self.category.addItems(config.CATEGORIES)
        self.qty = QSpinBox()
        self.qty.setRange(1, config.MAX_QTY)
        self.price = QLineEdit()
        for col, text in enumerate(("Item", "Category", "Quantity", "Price")):
            grid.addWidget(QLabel(text), 0, col)
        grid.addWidget(self.item, 1, 0)
        grid.addWidget(self.category, 1, 1)
        grid.addWidget(self.qty, 1, 2)
        grid.addWidget(self.price, 1, 3)
        self.apply_button = QPushButton("Apply to selected line")
        self.add_button = QPushButton("Add as new line")
        self.remove_button = QPushButton("Remove selected line")
        row = QHBoxLayout()
        for b in (self.apply_button, self.add_button, self.remove_button):
            row.addWidget(b)
        row.addStretch(1)
        grid.addLayout(row, 2, 0, 1, 4)
        grid.setColumnStretch(0, 1)

        self.save_button = QPushButton("Save order")
        self.cancel_button = QPushButton("Cancel")
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        bottom.addWidget(self.cancel_button)
        bottom.addWidget(self.save_button)

        layout = QVBoxLayout(self)
        layout.addWidget(title)
        layout.addWidget(info)
        layout.addWidget(box, 1)
        layout.addWidget(form_box)
        layout.addLayout(bottom)

        self.table.itemSelectionChanged.connect(self.fill_form)
        self.item.activated.connect(self.pick_from_menu)
        self.apply_button.clicked.connect(self.apply_line)
        self.add_button.clicked.connect(self.add_line)
        self.remove_button.clicked.connect(self.remove_line)
        self.save_button.clicked.connect(self.save)
        self.cancel_button.clicked.connect(self.reject)

        self.refresh()
        if self.lines:
            self.table.selectRow(0)

    def refresh(self):
        fill_table(self.table, [(l.item_name, l.category, l.qty, f"{l.unit_price:.2f}",
                                 f"{l.total:.2f}") for l in self.lines])

    def selected_index(self):
        rows = self.table.selectionModel().selectedRows()
        return rows[0].row() if rows else None

    def fill_form(self):
        index = self.selected_index()
        if index is None:
            return
        line = self.lines[index]
        self.item.setCurrentText(line.item_name)
        self.category.setCurrentText(line.category)
        self.qty.setValue(line.qty)
        self.price.setText(f"{line.unit_price:.2f}")

    def pick_from_menu(self, _index=None):
        menu_item = self.services.menu.find(self.item.currentText())
        if menu_item:
            self.category.setCurrentText(menu_item.category)
            self.price.setText(f"{menu_item.price:.2f}")

    def _menu_item_id(self, name):
        found = self.services.menu.find(name)
        return found.item_id if found else None

    def apply_line(self):
        index = self.selected_index()
        if index is None:
            warn(self, "No line selected", "Select a line in the table first.")
            return
        line = self.lines[index]
        try:
            line.item_name = self.item.currentText()
            line.qty = self.qty.value()
            line.unit_price = clean_price(self.price.text())
        except ValidationError as problem:
            warn(self, "Invalid input", str(problem))
            return
        line.category = self.category.currentText()
        line.item_id = self._menu_item_id(line.item_name)
        self.refresh()
        self.table.selectRow(index)

    def add_line(self):
        try:
            line = OrderLine(self.category.currentText(), self.item.currentText(),
                             clean_qty(self.qty.value()), clean_price(self.price.text()))
        except ValidationError as problem:
            warn(self, "Invalid input", str(problem))
            return
        line.item_id = self._menu_item_id(line.item_name)
        self.lines.append(line)
        self.refresh()
        self.table.selectRow(len(self.lines) - 1)

    def remove_line(self):
        index = self.selected_index()
        if index is None:
            warn(self, "No line selected", "Select a line in the table first.")
            return
        del self.lines[index]
        self.refresh()

    def save(self):
        if not self.lines and not ask_yes_no(
                self, "Sure?", f"No items are left. Void the whole of order #{self.order_id}?"):
            return
        try:
            self.services.orders.edit_order(self.user, self.order_id, self.lines)
        except (ValidationError, PermissionDenied, NotFoundError, StorageError) as problem:
            error(self, "Could not save", str(problem))
            return
        self.accept()


# ---------------------------------------------------------------- window
class MainWindow(QMainWindow):
    def __init__(self, services: Services):
        super().__init__()
        self.services = services
        self.setWindowTitle(config.APP_TITLE)
        self.resize(1000, 700)
        self.setStyleSheet(STYLE)
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)
        self.login_page = LoginPage(services)
        self.menu_page = MenuSetupPage(services)
        self.main_page = MainPage(services)
        for page in (self.login_page, self.menu_page, self.main_page):
            self.stack.addWidget(page)
        self.user = None

        self.login_page.loggedIn.connect(self.on_login)
        self.menu_page.startRequested.connect(self.show_main)
        self.main_page.menuSetupRequested.connect(self.show_menu_setup)
        self.main_page.logoutRequested.connect(self.show_login)
        self.show_login()

    def show_login(self):
        self.user = None
        self.login_page.reset()
        self.stack.setCurrentWidget(self.login_page)

    def on_login(self, user):
        self.user = user
        self.show_menu_setup()

    def show_menu_setup(self):
        self.menu_page.refresh()
        self.stack.setCurrentWidget(self.menu_page)

    def show_main(self):
        if self.main_page.user is not self.user:
            self.main_page.set_user(self.user)
        self.stack.setCurrentWidget(self.main_page)
