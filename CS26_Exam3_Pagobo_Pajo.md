# Cafeteria Log System (SQLite + PyQt Edition)
### CS 26 Exam 3 – Technical Documentation

## 1. Project Information

| Field | Detail |
|---|---|
| Project title | Cafeteria Log System – OOP, SQLite and PyQt edition |
| Students | Princess Dianne Riza Pagobo; [Partner full name] Pajo |
| Course / section | CS 26 – Software Development Fundamentals / [section] |
| Examination | Exam 3 (Weeks 6–7): Technical Documentation |
| Submission date | November 28, 2026 |
| Python / PyQt versions | Python 3.13.18, PyQt6 6.12.1 (Qt 6.12.0). These are the versions used to run the test suite and capture the screenshots. |
| Database | SQLite 3 through Python's built-in `sqlite3` module (file: `cafeteria.db`, created on first run) |
| Prototype | Exam 2 "Cafeteria Cashier & Audit System" (Tkinter + CSV). This exam keeps the idea and the vendor workflow, but the storage, the interface and the structure of the code were rewritten. |

**How to run**

```text
pip install PyQt6
python main.py                           # start the program
python -m unittest -v tests.test_app     # run the 31 automated tests
python tools/capture_screenshots.py      # re-create the screenshots and the PDF
python tools/verify_rollback.py          # the rollback investigation in section 8.3
```

Demo accounts created on first run: `tindera1 / demo123`, `tindera2 / demo456`, `supervisor / admin123`.
A small sample menu is also created when the menu table is empty.

**Project files**

```text
cafeteria_sqlite/
├── main.py            # entry point, builds the services and the window
├── config.py          # categories, limits, demo accounts, sample menu
├── models.py          # OOP layer: MenuItem family, Order, OrderLine, User family, validation
├── database.py        # Database class (connection, transaction, schema)
├── repositories.py    # all SQL lives here (UserRepository, MenuRepository, OrderRepository)
├── services.py        # business rules (AuthService, MenuService, OrderService, ReportService)
├── gui.py             # PyQt6 windows and dialogs
├── tests/test_app.py  # 31 unittest cases (23 logic/database, 8 GUI)
├── tools/             # screenshot capture and rollback investigation scripts
└── screenshots/       # evidence images used in this document
```

---

## 2. System Overview and Objectives

### 2.1 Problem
Cafeteria vendors (*tindera*) at the University of Mindanao record sales with pen-and-paper tally sheets. During peak hours the same person takes the order, writes the tally and handles money, so counts are skipped, totals are multiplied by hand, sheets get lost, and a mistake is crossed out with no record of who changed what. The Exam 2 prototype fixed this with CSV files. Its tests showed two weaknesses that this exam addresses:

* CSV files are rewritten as a whole when an order is edited, and nothing stops two rows from disagreeing with each other. There are no real constraints.
* Input validation was spread across the GUI code, so one screen checked the item name and another did not (see section 8.3).

### 2.2 Target users
* **Tindera** – non-technical vendors who log their own sales and may correct their own orders.
* **Supervisor** – a person who may correct any order and who reads the end-of-day totals.

### 2.3 Purpose and objectives
The system lets a vendor log sales quickly, keeps every record in a SQLite database, and produces an accurate end-of-day summary.

1. **Authenticate vendors** so every order is tied to a named user, with passwords stored as salted hashes.
2. **Manage the menu** (add, view, change price, remove) with validated names, categories and prices stored in a `menu_items` table.
3. **Record orders** as one order with many lines, saved atomically (all lines or nothing) in `orders` and `order_lines`.
4. **Keep records auditable**: edited orders are changed in place but every change is written to an `audit_log` table, and removed lines are marked `void` instead of deleted.
5. **Report the day**: quantity per item, total quantity and total sales, computed by SQL and excluding voided lines.
6. **Reject bad input before it reaches the database** using validation in the domain classes, plus database constraints as a second safety net.

### 2.4 Key features
Login, menu setup, kiosk-style order entry (category → item → quantity → Log item), Summary (cart), "Sure?" confirmation, Recent logs table, Edit order window, End-of-the-day window, role-based edit permission.

### 2.5 Input – Process – Output

| Input | Process | Output |
|---|---|---|
| Username and password | `AuthService.login` hashes the password and compares it with the stored hash | A `Tindera` or `Supervisor` object, or an error message |
| Menu entries (category, name, price) | `MenuItem.create` validates, `MenuRepository` inserts or updates | Updated menu table on screen |
| Item, quantity, "Log item", "Submit" | `Order.add_item` builds the cart, `OrderService.submit` → `OrderRepository.create` saves it in one transaction | Saved order, refreshed Recent logs |
| Edits in the Edit order window | `OrderService.edit_order` checks permission, builds an audit description, `OrderRepository.update` saves | Changed order, `edited` note, audit row |
| "End of the day" | `ReportService.end_of_day` runs `SELECT` / `GROUP BY` queries | Table of today's lines, per-item tally, totals |

### 2.6 Completed features versus planned enhancements
Everything in sections 2.4 and 3.1 is **implemented and tested**. Planned enhancements (not implemented) are listed in section 9.3.

---

## 3. Functional Requirements and Workflow

### 3.1 Functional requirements

| ID | Requirement | Status |
|---|---|---|
| FR1 | Only a user with a valid username and password can open the program. A wrong login shows "Wrong username or password." and clears the password box. | Implemented |
| FR2 | Passwords are never stored in plain text (PBKDF2-HMAC-SHA256 with a random salt per user). | Implemented |
| FR3 | The vendor can add a menu item, change its price or category, and remove it. | Implemented |
| FR4 | Item name must contain at least one letter and be at most 60 characters; price must be a number greater than 0. | Implemented |
| FR5 | The vendor builds an order by choosing a category, an item and a quantity (1 to 999). The same item logged twice becomes one line. | Implemented |
| FR6 | Submitting asks "Sure?" first; an empty Summary cannot be submitted. | Implemented |
| FR7 | An order and all its lines are saved in one transaction. | Implemented |
| FR8 | The tindera can edit an order (change item, quantity, price, add or remove lines). A tindera may edit only their own orders; a supervisor may edit any. | Implemented |
| FR9 | Every edit is recorded in `audit_log`; removed lines are voided, not deleted; an order whose lines are all removed becomes `void`. | Implemented |
| FR10 | "Recent logs" shows today's latest lines and marks edited orders. | Implemented |
| FR11 | "End of the day" shows all of today's lines, quantity per item, total quantity and total sales, without voided lines. | Implemented |
| FR12 | Data stays in `cafeteria.db` after the program closes. | Implemented |

### 3.2 Behaviour that changed from Exam 2
* The Exam 2 "Load previous menu" button is gone. The menu now lives in the `menu_items` table, so it is simply still there the next time the program starts. Prices are changed on the Menu setup screen.
* Exam 2 kept edit notes in the log row. This version keeps them in a separate `audit_log` table with the editor and the time.

### 3.3 Complete transaction workflow: processing a sale

1. The tindera starts the program; `main.py` opens `cafeteria.db`, creates the tables if needed and shows the **Login** page.
2. The tindera types the username and password and presses **Login**. `LoginPage.try_login` calls `AuthService.login`, which returns a `Tindera` object.
3. `MainWindow` shows **Menu setup**. The menu is read from `menu_items`. The tindera presses **Start logging**.
4. On the main page the tindera selects the category **Snack**. `MenuService.items_in("Snack")` loads the items, and each `MenuItem` supplies its own `display_label()`.
5. The tindera selects **J.co donuts**, presses **+** once (quantity 2) and presses **Log item**. `Order.add_item` creates an `OrderLine` (a copy of the name, category and current price) in the cart.
6. The Summary shows `J.co donuts x2 = 100.00` and "Order total: 100.00".
7. The tindera presses **Submit**. A "Sure?" box lists the lines and the total.
8. After **Yes**, `OrderService.submit` checks the order is not empty and calls `OrderRepository.create`, which inside one transaction inserts one `orders` row and one `order_lines` row per line, then commits.
9. The cart is replaced with a new empty `Order`, and **Recent logs** is reloaded from the database.
10. At the end of the day the tindera presses **End of the day**; the totals are computed by SQL.

### 3.4 Validation and how errors are shown

| Situation | Where it is checked | What the user sees |
|---|---|---|
| Wrong username/password | `AuthService.login` raises `AuthenticationError` | Warning box "Wrong username or password." (Figure 2) |
| Price empty, text, 0, negative, NaN, infinity | `clean_price` raises `ValidationError` | Warning box "Price must be a number greater than 0." (Figure 5) |
| Item name empty, numeric-only, symbols-only, over 60 characters | `clean_name` raises `ValidationError` | Warning box, e.g. "Item name must contain at least one letter." (Figure 6) |
| Quantity not a whole number, below 1 or above 999 | `clean_qty` raises `ValidationError`; the quantity controls are also limited (− stops at 1, `QSpinBox` range 1–999) | Warning box |
| Empty Summary submitted | `OrderService.submit` raises `ValidationError`; the GUI also checks first | Warning box "The summary is empty." (Figure 14) |
| Editing another tindera's order | `User.can_edit` returns `False` | Warning box "You can only edit your own orders." (Figure 13) |
| Database constraint violated or database unavailable | `Database.transaction` converts `sqlite3` errors to `StorageError` after `rollback()` | Critical box with the message |

---

## 4. OOP Design

### 4.1 Classes, Attributes and Methods

**Class relationship diagram**

```mermaid
classDiagram
    class MenuItem {
        -_item_id
        -_name
        -_price
        +CATEGORY
        +create(category, name, price)$ MenuItem
        +name
        +price
        +category
        +display_label() str
    }
    MenuItem <|-- BundleItem
    MenuItem <|-- StandaloneItem
    MenuItem <|-- BeverageItem
    MenuItem <|-- SnackItem
    class User {
        -_user_id
        -_username
        +can_edit(order) bool
    }
    User <|-- Tindera
    User <|-- Supervisor
    class Order {
        +user_id
        +order_id
        -_lines
        +lines
        +total
        +add_item(item, qty)
        +remove_line(index)
        +replace_active_lines(lines)
    }
    class OrderLine {
        -_item_name
        -_qty
        -_unit_price
        +total
        +copy()
    }
    Order "1" o-- "many" OrderLine
    Order ..> MenuItem : built from
    User ..> Order : can_edit
    class Database {
        +conn
        +initialize()
        +transaction()
        +query(sql, params)
    }
    class OrderRepository
    class MenuRepository
    class UserRepository
    OrderRepository --> Database
    MenuRepository --> Database
    UserRepository --> Database
    class OrderService
    class MenuService
    class AuthService
    class ReportService
    OrderService --> OrderRepository
    MenuService --> MenuRepository
    AuthService --> UserRepository
    ReportService --> OrderRepository
    class MainWindow
    MainWindow --> OrderService
    MainWindow --> MenuService
    MainWindow --> AuthService
    MainWindow --> ReportService
```

If the preview does not render the diagram, the same relationships in words: `BundleItem`, `StandaloneItem`, `BeverageItem` and `SnackItem` **inherit** from `MenuItem`; `Tindera` and `Supervisor` inherit from `User`; an `Order` **contains** many `OrderLine` objects; the GUI talks only to the **service** classes, the services talk to the **repository** classes, and only the repositories talk to `Database`.

**Why the code is split in layers.** Each layer has one job, so a mistake is easy to locate: `models.py` knows the business rules but no SQL, `repositories.py` knows SQL but no windows, and `gui.py` knows windows but no SQL. This also made it possible to test everything except the windows without opening a window.

**Class table**

| Class | Responsibility | Key attributes | Key methods |
|---|---|---|---|
| `MenuItem` (+ 4 subclasses) | One sellable item; validates its own name and price | `_item_id`, `_name`, `_price`, `CATEGORY` | `create()` (factory), `display_label()`, property setters |
| `OrderLine` | One item and quantity in an order; keeps a price snapshot | `_item_name`, `_qty`, `_unit_price`, `line_id`, `status` | `total`, `copy()`, `summary()` |
| `Order` | The cart before saving and the saved order afterwards | `user_id`, `order_id`, `created_at`, `status`, `_lines` | `add_item()`, `remove_line()`, `total`, `is_empty()` |
| `User`, `Tindera`, `Supervisor` | Who is logged in and what they may do | `_user_id`, `_username`, `ROLE` | `can_edit(order)` |
| `Database` | Owns the SQLite connection, the schema and transactions | `path`, `_conn` | `initialize()`, `transaction()`, `query()`, `close()` |
| `UserRepository` | SQL for users and password hashing | `db` | `add()`, `authenticate()`, `seed_demo_users()` |
| `MenuRepository` | SQL for `menu_items` | `db` | `create()`, `get_all()`, `get_by_category()`, `find_by_name()`, `update()`, `delete()` |
| `OrderRepository` | SQL for orders, lines, audit and reports | `db` | `create()`, `get()`, `update()`, `recent_lines()`, `day_lines()`, `tally()`, `audit_trail()` |
| `AuthService` / `MenuService` / `OrderService` / `ReportService` | Business rules that sit between the GUI and the repositories | one repository each | `login()`, `save_item()`, `submit()`, `edit_order()`, `end_of_day()` |
| `Services` | Creates every repository and service from one `Database` | all of the above | `prepare()` |
| `MainWindow`, `LoginPage`, `MenuSetupPage`, `MainPage`, `EditOrderDialog`, `EndOfDayDialog` | PyQt screens (section 6) | widgets | slots such as `try_login()`, `log_item()`, `submit()` |

### 4.2 Objects, Constructors, Encapsulation, Inheritance and Polymorphism

**Objects and constructors.** An object is created whenever the program needs one concrete thing: each menu row becomes a `MenuItem` object, each customer gets a new `Order` object, and each logged item becomes an `OrderLine`. The constructor does the validation so that an invalid object can never exist:

```python
class MenuItem:
    def __init__(self, name, price, item_id=None):
        self._item_id = item_id
        self._name = clean_name(name)     # raises ValidationError if the name is bad
        self._price = clean_price(price)  # raises ValidationError if the price is bad
```

**Encapsulation.** The data inside an object is stored in underscore attributes and is changed only through properties, so every change passes through validation. `Order` also hides its list of lines and hands out a read-only tuple, so other code must use `add_item()` or `remove_line()`.

```python
@property
def price(self) -> float:
    return self._price

@price.setter
def price(self, value):
    self._price = clean_price(value)   # a bad value raises and the old price stays

@property
def lines(self) -> tuple:
    """Read-only view. Changes must go through the methods below."""
    return tuple(self._lines)
```
Test `T07` proves both: assigning `-1` raises `ValidationError` and leaves the price at `15.0`, and `Order.lines.append(...)` raises `AttributeError`.

**Inheritance.** The four categories share the code in `MenuItem` and add only what is different. Each subclass registers itself by category name, which is how the factory `MenuItem.create("Snack", ...)` picks the right class. The users work the same way:

```python
class MenuItem:
    _registry: dict[str, type] = {}
    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        MenuItem._registry[cls.CATEGORY] = cls

class BeverageItem(MenuItem):
    CATEGORY = "Beverage"

class Tindera(User):
    ROLE = "tindera"

class Supervisor(User):
    ROLE = "supervisor"
```

**Polymorphism.** The same method name gives different behaviour depending on the object's class. The GUI calls `display_label()` on every item without caring which category it is, and `OrderService` calls `can_edit()` without caring which kind of user it has:

```python
class BundleItem(MenuItem):
    def display_label(self) -> str:       # "Merienda Bundle (bundle) - 60.00"
        return f"{self._name} (bundle) - {self._price:.2f}"

class Tindera(User):
    def can_edit(self, order) -> bool:    # only their own orders
        return order.user_id == self.user_id

class Supervisor(User):
    def can_edit(self, order) -> bool:    # any order
        return True
```
`StandaloneItem` and `SnackItem` do not override `display_label()` and use the base version, which is normal inheritance behaviour. Tests `T02` and `T21` check these cases.

**How the classes collaborate during a sale** (workflow 3.3, steps 5–9):

```text
MainPage.log_item()            -> Order.add_item(MenuItem, qty)      -> creates OrderLine
MainPage.submit()              -> OrderService.submit(order)         -> checks order.is_empty()
OrderService.submit()          -> OrderRepository.create(order)      -> Database.transaction()
OrderRepository.create()       -> INSERT orders, INSERT order_lines  -> commit()
MainPage.refresh_recent()      -> OrderService.recent()              -> OrderRepository.recent_lines()
```

---

## 5. SQLite Database Design

### 5.1 Tables and Relationships

The database is a single file, `cafeteria.db`, next to the program (the path is `config.DB_PATH`). It has five tables. `Database.initialize()` creates them with `CREATE TABLE IF NOT EXISTS`, so running the program again never destroys data. Almost all tests use `:memory:` databases (one test uses a temporary file) so they never touch the real file.

```mermaid
erDiagram
    users ||--o{ orders : "takes"
    orders ||--|{ order_lines : "contains"
    menu_items |o--o{ order_lines : "sold as"
    orders ||--o{ audit_log : "changed by"
    users ||--o{ audit_log : "edited by"
```

In words: one **user** takes many **orders**; one order has one or more **order_lines**; a line points to the **menu_item** it came from (the link may become empty if the item is later deleted); each edit of an order adds a row to **audit_log**, which also points to the user who edited it.

```sql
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
    category TEXT NOT NULL CHECK (category IN ('Bundle', 'Standalone', 'Beverage', 'Snack')),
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
```
(In `database.py` the category list inside the `CHECK` is generated from `config.CATEGORIES`, so there is one source of truth.)

**Design reasons**

| Decision | Reason |
|---|---|
| `order_lines` copies `item_name`, `category` and `unit_price` instead of only pointing to `menu_items` | Prices change daily. A past sale must keep the price it was actually sold at, even if the menu changes or the item is deleted. Test `T14` checks this. |
| `item_id ... ON DELETE SET NULL` | Removing an item from the menu must not delete or break old sales. |
| `order_id ... ON DELETE CASCADE` | If an order row were ever deleted, its lines and audit rows would not be left orphaned. (The program itself never deletes orders; see 5.2.) |
| `CHECK` constraints on price, quantity, status, role, category | A second safety net: even a bug in the Python code cannot store a negative quantity (see the investigation in 8.3). |
| `status` columns (`ok` / `void`) | "Nothing is ever erased" from Exam 2 is kept: a removed line stays in the table and is excluded from totals. |
| `COLLATE NOCASE` on names | "barbeque" and "Barbeque" are the same item. |
| Indexes on `created_at` and `order_id` | The daily screens filter by date and the edit window loads lines by order. |

### 5.2 CRUD Operations and Transactions

All SQL is in `repositories.py` and **every value is passed as a `?` parameter**, never pasted into the text of the query. This prevents SQL injection; test `T12` saves the item name `x'); DROP TABLE menu_items;--` and confirms it is stored as ordinary text and the table survives.

| Entity | Operation | Function | Parameterized SQL |
|---|---|---|---|
| Menu item | **Create** | `MenuRepository.create` | `INSERT INTO menu_items (name, category, price) VALUES (?, ?, ?)` |
| Menu item | **Retrieve** | `get_all`, `get_by_category`, `find_by_name` | `SELECT * FROM menu_items WHERE category = ? ORDER BY name` |
| Menu item | **Update** | `MenuRepository.update` | `UPDATE menu_items SET name = ?, category = ?, price = ? WHERE item_id = ?` |
| Menu item | **Delete** | `MenuRepository.delete` | `DELETE FROM menu_items WHERE item_id = ?` |
| User | Create / Retrieve | `UserRepository.add`, `authenticate` | `INSERT INTO users (username, password_hash, salt, role) VALUES (?, ?, ?, ?)` / `SELECT * FROM users WHERE username = ?` |
| Order | **Create** | `OrderRepository.create` | `INSERT INTO orders (user_id, created_at) VALUES (?, ?)` then `INSERT INTO order_lines (...) VALUES (?, ?, ?, ?, ?, ?)` per line |
| Order | **Retrieve** | `OrderRepository.get`, `recent_lines`, `day_lines` | `SELECT * FROM order_lines WHERE order_id = ? ORDER BY line_id` and joined day queries filtered by `date(o.created_at) = ?` |
| Order | **Update** | `OrderRepository.update` | `UPDATE order_lines SET item_id = ?, item_name = ?, category = ?, qty = ?, unit_price = ? WHERE line_id = ? AND order_id = ?`, `INSERT` for new lines, `UPDATE order_lines SET status = 'void' WHERE line_id = ?` for removed ones |
| Order | **Delete** | *Not a hard delete by design.* Removing lines is a soft delete (`status = 'void'`); an order with no active lines gets `orders.status = 'void'`. | `UPDATE orders SET status = ? WHERE order_id = ?` |
| Audit | Create / Retrieve | `update` writes, `audit_trail` reads | `INSERT INTO audit_log (order_id, user_id, changed_at, description) VALUES (?, ?, ?, ?)` |
| Report | Retrieve | `OrderRepository.tally` | `SELECT l.item_name, SUM(l.qty), ROUND(SUM(l.qty * l.unit_price), 2) ... WHERE date(o.created_at) = ? AND l.status = 'ok' AND o.status = 'ok' GROUP BY l.item_name` |

Excerpt – the update function for a menu item, including the "not found" check:

```python
def update(self, item: MenuItem):
    with self.db.transaction() as cx:
        cur = cx.execute("UPDATE menu_items SET name = ?, category = ?, price = ? "
                         "WHERE item_id = ?",
                         (item.name, item.category, item.price, item.item_id))
        if cur.rowcount == 0:
            raise NotFoundError("That menu item no longer exists.")
```

**Connection management.** `Database` opens the connection once, the first time it is needed, sets `row_factory = sqlite3.Row` (so columns are read by name) and runs `PRAGMA foreign_keys = ON`. That pragma matters because SQLite ignores foreign keys unless it is switched on for every connection; test `T13` shows an order for a user that does not exist is rejected. `main.py` calls `db.close()` when the window closes.

**commit() and rollback().** Every write goes through one context manager, so there is no way to forget either call:

```python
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
        conn.rollback()      # our own errors (ValueError, ...) also undo the work
        raise
```

Two operations need more than one SQL statement, which is why they use one transaction: saving an order (one `orders` row plus its lines) and editing an order (updates, inserts, voids and the audit row). If any statement fails, none of them stay. Section 8.3 shows this with real output.

**Database error handling.** `sqlite3` errors never reach the user raw. `Database` converts them to `StorageError` with a readable message, and each GUI slot catches `StorageError` and shows it in a message box. Starting the program with an unreadable database shows a "Cannot start" box instead of a traceback.

---

## 6. PyQt GUI Design and Application Integration

### 6.1 Screens

`MainWindow` is a `QMainWindow` that holds a `QStackedWidget`; only one page is visible at a time. `EditOrderDialog` and `EndOfDayDialog` are `QDialog` windows opened on top of the main page.

| Screen | Purpose | Main controls | Screenshot |
|---|---|---|---|
| `LoginPage` | Identify the vendor | `QLineEdit` (username), `QLineEdit` in password mode, `QPushButton` Login | Figures 1–3 |
| `MenuSetupPage` | Create, change and remove menu items | `QTableWidget` (menu), `QComboBox` (category), `QLineEdit` ×2 (name, price), `QPushButton` Add/Update, Remove selected, Start logging | Figures 4–7 |
| `MainPage` | Log orders and review the day | `QListWidget` ×3 (categories, items, Summary), `QPushButton` −, +, Log item, Remove selected, Submit, `QLabel` (price, quantity, total), `QTableWidget` (Recent logs), buttons Edit order, End of the day, Menu setup, Log out | Figures 8–10, 12 |
| `EditOrderDialog` | Correct a saved order | `QTableWidget` (lines), editable `QComboBox` (item), `QComboBox` (category), `QSpinBox` (quantity), `QLineEdit` (price), buttons Apply, Add as new line, Remove selected line, Save order, Cancel | Figure 11 |
| `EndOfDayDialog` | Read-only daily report | `QTableWidget` (all lines), `QLabel` (tally and totals) | Figure 15 |

**Layout.** Pages are built with layout managers rather than fixed positions: `QVBoxLayout` / `QHBoxLayout` for rows and columns, `QGridLayout` for the form rows, `QFormLayout` for the login box, and `QGroupBox` to give each region a titled border. This keeps the window usable when it is resized. One style sheet (`STYLE` in `gui.py`) gives all screens the same look.

### 6.2 Signals and slots

Qt widgets emit **signals** (for example `clicked`); a **slot** is the method connected to it. The important connections:

| Signal | Slot | Effect |
|---|---|---|
| `login_button.clicked`, `password.returnPressed` | `LoginPage.try_login` | Authenticate; emit `loggedIn(user)` on success |
| `LoginPage.loggedIn` (custom `pyqtSignal`) | `MainWindow.on_login` | Remember the user and show Menu setup |
| `table.itemSelectionChanged` (menu) | `MenuSetupPage.fill_form` | Copy the selected row into the form |
| `save_button.clicked` | `MenuSetupPage.save_item` | Validate and save through `MenuService` |
| `start_button.clicked` → `startRequested` | `MainWindow.show_main` | Open the main page for the current user |
| `categories.currentRowChanged` | `MainPage.on_category` | Load items of that category |
| `item_list.currentRowChanged` | `MainPage.on_item` | Show the price |
| `plus.clicked`, `minus.clicked` | `MainPage.change_qty` | Change quantity, never below 1 or above 999 |
| `log_button.clicked` | `MainPage.log_item` | Add to the cart |
| `submit_button.clicked` | `MainPage.submit` | Confirm, then save the order |
| `edit_button.clicked` | `MainPage.edit_order` | Open `EditOrderDialog` for the selected row |
| `item.activated` (Edit dialog) | `EditOrderDialog.pick_from_menu` | Fill category and current price from the menu |
| `save_button.clicked` (Edit dialog) | `EditOrderDialog.save` | Save the edited order through `OrderService.edit_order` |

### 6.3 Input validation in the GUI
The windows do not contain their own rules. They pass the text to the service/model layer and show the exception message. The only GUI-level restrictions are controls that cannot produce bad values: the **−** button stops at 1, and the Edit window's quantity is a `QSpinBox` limited to 1–999. The price is a `QLineEdit` on purpose, so that the validation in `clean_price` is exercised on real text.

### 6.4 Flow from user action to database and back

```text
User clicks "Submit"
   -> MainPage.submit()                  (PyQt slot; shows the "Sure?" box)
   -> OrderService.submit(order)         (business rule: order must not be empty)
   -> OrderRepository.create(order)      (SQL)
   -> Database.transaction()             (INSERT ... ; commit() or rollback())
   <- order id returned / StorageError raised
   -> MainPage.refresh_recent()          (SELECT ...) and the Recent logs table updates
   or QMessageBox "Could not save"       (GUI feedback on failure)
```

Slot pattern used everywhere (from `MenuSetupPage.save_item`):

```python
def save_item(self):
    try:
        result = self.services.menu.save_item(
            self.category.currentText(), self.name.text(), self.price.text())
    except ValidationError as problem:
        warn(self, "Invalid input", str(problem))      # user mistake -> warning
        return
    except StorageError as problem:
        error(self, "Could not save", str(problem))    # database problem -> error
        return
    self.status.setText(f"Item {result}: {self.name.text().strip()}")
    self.refresh()
```

### 6.5 Screenshots from the running application

The screenshots were produced by `tools/capture_screenshots.py`, which opens the real windows, performs the clicks with `QTest` and saves each widget with `widget.grab()`. The program ran on Qt's *offscreen* platform, so message boxes appear without a window title bar. All 15 images are also compiled in `CS26_Exam3_Pagobo_Pajo.pdf`.

![Figure 1 – Login screen](screenshots/01_login.png)
![Figure 2 – Wrong password gives "Login failed"](screenshots/02_message_box.png)
![Figure 3 – Still on the login screen after the failure](screenshots/03_login_still_locked.png)
![Figure 4 – Menu setup loaded from the menu_items table](screenshots/04_menu_setup.png)
![Figure 5 – Price "-" is rejected](screenshots/05_message_box.png)
![Figure 6 – Numeric-only item name is rejected](screenshots/06_message_box.png)
![Figure 7 – A valid item is added (Create)](screenshots/07_menu_item_added.png)
![Figure 8 – Main screen with two lines in the Summary](screenshots/08_main_cart.png)
![Figure 9 – "Sure?" confirmation before saving](screenshots/09_message_box.png)
![Figure 10 – Order saved, Recent logs refreshed](screenshots/10_main_after_submit.png)
![Figure 11 – Edit order window with the quantity changed to 3](screenshots/11_edit_order.png)
![Figure 12 – Recent logs marks the edited order](screenshots/12_main_edited.png)
![Figure 13 – Editing another tindera's order is refused](screenshots/13_message_box.png)
![Figure 14 – Empty Summary cannot be submitted](screenshots/14_message_box.png)
![Figure 15 – End of the day: lines, tally and totals](screenshots/15_end_of_day.png)

---

## 7. Implemented Functions

| Layer | Function / method | What it does |
|---|---|---|
| Validation (`models.py`) | `clean_name`, `clean_price`, `clean_qty` | Trim and check input; raise `ValidationError` with a readable message |
| Models | `MenuItem.create` | Factory that returns the right subclass for a category |
| Models | `Order.add_item` | Adds an item to the cart; the same item increases the existing line |
| Models | `Order.total`, `OrderLine.total` | Computed totals (voided lines excluded) |
| Models | `User.can_edit` (overridden) | Edit permission rule per role |
| Database | `Database.initialize`, `transaction`, `query` | Create tables; commit/rollback; run `SELECT`s |
| Repositories | CRUD methods listed in section 5.2 | All SQL |
| Repositories | `UserRepository.authenticate` | Hash the typed password with the stored salt and compare with `hmac.compare_digest` |
| Services | `AuthService.login` | Return a `User` or raise `AuthenticationError` |
| Services | `MenuService.save_item` | Validate, then insert a new item or update an existing one (same name) |
| Services | `OrderService.submit` | Reject an empty order; save the order |
| Services | `OrderService.edit_order` | Load the order, check `can_edit`, reject voided orders, build the audit text, save |
| Services | `ReportService.end_of_day` | Today's lines, per-item tally, total quantity and total sales (`DaySummary`) |
| GUI | `try_login`, `save_item`, `remove_item`, `log_item`, `submit`, `edit_order`, `apply_line`, `save`, `end_of_day` | Slots described in section 6 |

Example of what the audit trail records, produced by test `T18` (quantity edited from 5 to 3):

```text
tindera1: edited Barbeque: qty 5 -> 3
```

---

## 8. Testing, Debugging, and Results

### 8.1 How the tests were run
`python -m unittest -v tests.test_app` runs 31 automated tests. 23 test the model, SQLite and service layers (`T01`–`T23`); 8 drive the real PyQt windows with `QTest` (`G01`–`G08`) while the message boxes are replaced by a recorder so a test can read exactly which message the user would see. Each test builds its own in-memory database. The complete output is saved in `tests/test_results.txt`.

**Result of the run on 2026-11-28:** `Ran 31 tests in 3.2s` – `OK` (31 passed, 0 failed, 0 errors).

The test that was *written first and failed in the Exam 2 prototype* is listed separately in section 8.3. All 31 tests passed the first time they were run against this version; no new defect was found in this build, so no test in this table was changed to make it pass.

### 8.2 Test cases

The table lists the most important cases. Every row is a real test in `tests/test_app.py` (the ID is part of the test name). "Actual result" is what the test asserted and observed when run.

| Test ID | Feature | Input / precondition | Expected result | Observed actual result | Status | Evidence |
|---|---|---|---|---|---|---|
| T01 | Normal: menu item creation | `MenuItem.create` with "Snack", "Bundle", "Beverage" | The matching subclass is returned | `SnackItem`, `BundleItem`, `BeverageItem` returned | Pass | `test_T01`, Figure 7 |
| T02 | Polymorphism | Call `display_label()` on three categories | Different text per class | `"Piattos - 15.00"`, `"Iced tea (drink) - 25.00"`, `"Combo (bundle) - 60.00"` | Pass | `test_T02`, Figure 8 |
| T03 | Boundary: invalid price | Prices `-`, `0`, `-5`, `abc`, `nan`, `inf`, empty | Every one rejected, nothing saved | `ValidationError` raised for all 7 | Pass | `test_T03`, Figure 5 |
| T04 | Invalid item name | `123`, `*`, spaces, empty, 61 characters | Every one rejected | `ValidationError` raised for all 5 | Pass | `test_T04`, Figure 6 |
| T05 | Boundary: quantity | `*`, `0`, `-1`, `2.5`, empty, `1000` rejected; `1` and `999` accepted | Only 1–999 accepted | Six rejected; 1 and 999 accepted | Pass | `test_T05` |
| T08 | CRUD: menu item | Create, find (different letter case), update price, delete | Each step visible in the database | Added, found as "piattos", updated 15→18, deleted (`find` returned `None`) | Pass | `test_T08`, Figures 4, 7 |
| T09 | Save an order | Submit 2 × J.co donuts + 1 × Dunkin donuts | Two lines saved, total 150.00 | 2 active lines, total 150.0, tindera "tindera1" | Pass | `test_T09`, Figure 10 |
| T10 | Failure: empty order | Submit an empty cart | Rejected, no row saved | `ValidationError`; `orders` table still has 0 rows | Pass | `test_T10`, Figure 14 |
| T11 | Transaction rollback | One valid line plus one line corrupted to qty 0 | Database rejects it; no partial order remains | `StorageError` ("CHECK constraint failed: qty > 0"); 0 rows in `orders` and `order_lines` | Pass | `test_T11`, section 8.3 |
| T12 | SQL injection | Item name `x'); DROP TABLE menu_items;--` | Stored as text; table survives | Name stored exactly; table still present | Pass | `test_T12` |
| T13 | Foreign key | Insert an order for user id 999 | Rejected | `StorageError` | Pass | `test_T13` |
| T14 | Keep history | Sell 3 Barbeque, then delete Barbeque from the menu | Old sale unchanged | Line still "Barbeque", qty 3, price 20.0; `item_id` is `None` | Pass | `test_T14` |
| T15 | Persistence | Save an order in a file database, close, reopen | Order still there | Total 80.0 read back from the reopened file | Pass | `test_T15` |
| T16 | Failure: login | Wrong password, unknown user, blank fields | All rejected | `AuthenticationError` for all four cases | Pass | `test_T16`, Figure 2 |
| T17 | Password storage | Read the `users` table | No plain-text passwords | Hash is 64 hex characters and differs from every demo password | Pass | `test_T17` |
| T18 | Edit + audit | Change quantity 5 → 3 | Total recalculated, audit row written | Total 60.0; one audit row containing `qty 5 -> 3` | Pass | `test_T18`, Figures 11, 12 |
| T19 | Soft delete | Remove one of two lines | Line stays in table as `void`, excluded from totals | Statuses `['ok','void']`; day total 40.0 | Pass | `test_T19` |
| T21 | Permissions | tindera2 edits tindera1's order; supervisor edits it | tindera2 refused, supervisor allowed | `PermissionDenied` for tindera2; supervisor edit saved (total 80.0) | Pass | `test_T21`, Figure 13 |
| T22 | Failed edit rolls back | Edit that also contains a line id that is not in the order | Nothing changes | `StorageError`; quantity still 2; no audit row | Pass | `test_T22` |
| T23 | End-of-day totals | The Exam 2 sample (nmn ×20 voided, yunmmy ×90, 2 + 1 donuts, barbeque, tea) | 96 items, 2040.00 | 96 items, 2040.0 sales; yunmmy = 90 | Pass | `test_T23`, Figure 15 |
| G01 | GUI: wrong password | Login with a wrong password | "Login failed" box, stay on login, password cleared | Exactly that message shown; page unchanged; box cleared | Pass | `test_G01`, Figures 2–3 |
| G02 | GUI: invalid menu input | Prices `-` and `0`; names `123` and empty | A warning for each; menu unchanged | One warning each (4 of 4); row count unchanged | Pass | `test_G02`, Figures 5–6 |
| G03 | GUI: complete sale | Login → Start logging → Snack → J.co donuts → + → Log item → Submit → Yes | Order saved and shown | Cart total 100.00; cart emptied; one Recent-logs row "J.co donuts"; day sales 100.0 | Pass | `test_G03`, Figures 8–10 |
| G04 | GUI: declining "Sure?" | Submit, answer No | Nothing saved | 0 rows in `orders`; cart kept | Pass | `test_G04`, Figure 9 |
| G05 | GUI: boundary quantity and empty Summary | Press − at quantity 1; press Submit with empty Summary | Quantity stays 1; "The summary is empty." | Both as expected | Pass | `test_G05`, Figure 14 |
| G06 | GUI: edit order | Open Edit window, set quantity 3, Apply, Save | Recent logs shows 3 and "edited" | Quantity cell "3", note cell "edited" | Pass | `test_G06`, Figures 11–12 |
| G07 | GUI: permission | tindera2 opens tindera1's order; supervisor opens it | tindera2 blocked, supervisor allowed | "Not allowed" box for tindera2; supervisor's window loads | Pass | `test_G07`, Figure 13 |
| G08 | GUI: end of day | Two lines sold | Table, tally and totals | 2 rows; "Barbeque: 2" in tally; "Total sales: 90.00" | Pass | `test_G08`, Figure 15 |

(The remaining tests `T06`, `T07` and `T20` cover merging lines, encapsulation and voiding a whole order, and are in `tests/test_results.txt`.)

### 8.3 Debugging and verification investigations

#### Investigation 1 – Defects found in the Exam 2 prototype, and the retest

**What was observed.** The Exam 2 test table (CSV prototype) recorded two failures:

| Exam 2 test | Input | Expected | Observed in the prototype |
|---|---|---|---|
| 2. Boundary input | Create a `-` amount | Error "Must be an integer" and/or "Invalid Menu Name" | Only the integer error was displayed |
| 3. Invalid input | Change an item name into an integer, quantity to `*` | Error for the invalid name and the quantity | No error message for the invalid food name |

**What was checked.** The Exam 2 table does not record which name was typed in test 2, so both failures were traced through the prototype code (`gui.py`): `MenuSetupScreen.add_item` and `EditOrderWindow.read_form` only tested `item == ""` for the name. They validated the price and quantity with `try/except`, but a name such as `123` is not empty, so it was accepted. The quantity `*` *was* rejected ("Quantity must be a whole number, 1 or more."), which matches the screenshot in the Exam 2 table; the failure was only the missing name check.

**Root cause.** Validation was written separately inside each screen, and the name rule was forgotten on both screens.

**Fix.** Validation now exists once, in `clean_name`, `clean_price` and `clean_qty`, and it runs inside the `MenuItem` and `OrderLine` constructors and setters. Every screen goes through those objects, so a rule cannot be missing on one screen. `clean_name` requires at least one letter. The database also has `CHECK` constraints as a second layer.

**Retest (this version).**

| Retest | Result |
|---|---|
| Price `-` (and `0`, `abc`, `nan`, `inf`, empty) – tests `T03`, `G02`, Figure 5 | Rejected with "Price must be a number greater than 0." |
| Name `123` (and `*`, empty, blanks) – tests `T04`, `G02`, Figure 6 | Rejected with a message (the previously missing one) |
| Quantity `*` – test `T05` | Rejected; the Edit window now also uses a `QSpinBox` so letters cannot be typed |

#### Investigation 2 – Verifying that rollback really protects the data

**Question.** `T11` passes, but does it pass *because* of `rollback()`, or would the data be clean anyway?

**What was checked.** `tools/verify_rollback.py` submits the same broken order twice: one valid line (2 × Barbeque) and one line whose quantity is forced to 0 to break `CHECK (qty > 0)`. Run A uses the real `Database.transaction()`. Run B uses a copy of it with the `rollback()` calls removed.

**Evidence (real output, saved in `tests/verify_rollback_output.txt`):**

```text
A. real transaction() with rollback
  before (orders, lines): (0, 0)
  error:  StorageError: The database rejected the data: CHECK constraint failed: qty > 0
  after  (orders, lines): (0, 0)

B. transaction() WITHOUT rollback
  before (orders, lines): (0, 0)
  error:  IntegrityError: CHECK constraint failed: qty > 0
  after  (orders, lines): (1, 1)
```

**What the evidence shows.** With rollback the failed save leaves nothing. Without it, the `orders` row and the first (valid) line stay in the database even though the user saw an error: a half-saved order that would be counted in the day's totals. This confirms the transaction design is needed and that `T11` and `T22` test something real.

### 8.4 Limits of this testing
* GUI tests use `QTest` on Qt's offscreen platform and replace the message boxes with a recorder. They show what the program *asks* the user, not how a real dialog looks on a physical screen; the screenshots of message boxes lack a title bar for the same reason.
* The tests ran in one environment (Python 3.13.18, PyQt6 6.12.1). They have not been run on other Python or PyQt versions.
* There is no automated test for two people using the same database file at once, or for starting the program with a corrupted database file (the "Cannot start" box in `main.py` was not exercised by a test).

---

## 9. Conclusion and Limitations

### 9.1 Objectives achieved
All six objectives in section 2.3 are met and covered by tests: authenticated users with hashed passwords, validated menu management, atomic orders, auditable edits, SQL end-of-day reports, and one shared validation layer with database constraints behind it. The OOP design (inheritance for items and users, polymorphism through `display_label()` and `can_edit()`, encapsulation through properties) is used by the working program and not only described.

### 9.2 Limitations (these are real, current limitations)
* **One computer, one file.** `cafeteria.db` is local; several computers cannot share records.
* **No account management screen.** Users come from `config.DEMO_USERS` the first time the database is created; there is no screen to add users or change passwords.
* **The edit window can change a unit price freely** (it must be above 0). The audit log records the change, but there is no rule limiting who may discount.
* **The menu is not per day.** Prices stay until someone changes them; there is no history of past menus (past sales keep their own price).
* **Dates use the computer's clock** and are stored as local text (`YYYY-MM-DD HH:MM:SS`).
* **Orders are never hard-deleted.** This is intentional for auditing, but there is no archive or cleanup feature.
* **Not tested** on other operating systems or with a touchscreen.

### 9.3 Future enhancements (NOT implemented)
* Add/disable users and change passwords from the program.
* Stock tracking with low-stock warnings.
* Weekly and monthly reports with export to CSV or PDF.
* Printed receipts and cash/change handling.
* A database shared over a network, or a server database instead of a local SQLite file.

---

## 10. References

* Python Software Foundation. *sqlite3 – DB-API 2.0 interface for SQLite databases.* https://docs.python.org/3/library/sqlite3.html
* SQLite Consortium. *SQLite Foreign Key Support.* https://www.sqlite.org/foreignkeys.html
* SQLite Consortium. *CREATE TABLE* (CHECK constraints, collation). https://www.sqlite.org/lang_createtable.html
* Riverbank Computing. *PyQt6 Reference Guide.* https://www.riverbankcomputing.com/static/Docs/PyQt6/
* The Qt Company. *Signals & Slots.* https://doc.qt.io/qt-6/signalsandslots.html
* Python Software Foundation. *unittest – Unit testing framework.* https://docs.python.org/3/library/unittest.html
* Python Software Foundation. *hashlib.pbkdf2_hmac* and *hmac.compare_digest.* https://docs.python.org/3/library/hashlib.html
* Our own earlier work: *CS 26 Exam 2 – Cafeteria Cashier & Audit System* (Tkinter + CSV prototype), used as the starting design and as the source of the defects in section 8.3.
