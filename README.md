# Cafeteria Log System

A desktop program for cafeteria vendors (*tindera*) to log sales, correct mistakes with an audit trail, and see the end-of-day totals. Built for CS 26 Exam 3 with **OOP**, **SQLite** and **PyQt6**.

## Features

- Login with salted, hashed passwords (tindera and supervisor roles)
- Menu setup: add, change price, remove items (validated name, category, price)
- Kiosk-style order entry: category -> item -> quantity -> Log item -> Submit
- Edit saved orders; every change is recorded in an audit log, and removed lines are voided, never deleted
- A tindera can edit only their own orders; a supervisor can edit any
- End-of-the-day report: quantity per item, total quantity, total sales

## Requirements

- Python 3.12 or 3.13 recommended (not tested on newer versions)
- PyQt6 (`pip install PyQt6`)
- Nothing else: SQLite comes with Python

## Run

```text
pip install PyQt6
python main.py
```

In PyCharm: open the `cafeteria_sqlite` **folder** (File -> Open), then right-click `main.py` -> Run.

The first run creates `cafeteria.db` next to `main.py` with demo data.

| Username | Password | Role |
|---|---|---|
| tindera1 | demo123 | tindera |
| tindera2 | demo456 | tindera |
| supervisor | admin123 | supervisor |

To start over with a clean database, close the program and delete `cafeteria.db`.

## Tests

```text
python -m unittest -v tests.test_app
```

31 tests: 23 for models, SQLite and services, 8 that drive the real PyQt windows. The last recorded run is in `tests/test_results.txt`.

Other scripts:

```text
python tools/capture_screenshots.py   # re-creates screenshots/ and the screenshots PDF
python tools/verify_rollback.py       # shows commit/rollback protecting the data
```

## Project layout

```text
main.py            entry point
config.py          categories, limits, demo accounts, sample menu
models.py          OOP classes: MenuItem family, Order, OrderLine, User family, validation
database.py        Database class: connection, schema, commit/rollback
repositories.py    all SQL (parameterized)
services.py        business rules between the GUI and the repositories
gui.py             PyQt6 windows and dialogs
tests/             automated tests and recorded results
tools/             screenshot and rollback scripts
screenshots/       evidence images for the documentation
CS26_Exam3_Pagobo_Pajo.md / .pdf   the Exam 3 documentation and screenshots PDF
```

## Troubleshooting

| Problem | Fix |
|---|---|
| `ModuleNotFoundError: No module named 'PyQt6'` | Run `python -m pip install PyQt6` in the PyCharm Terminal (Alt+F12) |
| pip itself fails inside `.venv`, especially on Python 3.15 | Delete `.venv` and create a new interpreter from Python 3.12 or 3.13 |
| `DLL load failed ... Application Control policy has blocked this file` | Windows is blocking Qt DLLs. In PowerShell: `Get-ChildItem -Recurse <project folder> \| Unblock-File`. Otherwise move the project out of Downloads, or check Smart App Control. A school-managed PC may need IT. |
| Text or buttons invisible (washed-out window) | Windows dark mode clashing with the light theme. Fixed in the current `gui.py`; make sure you have the latest copy. |

## Known limitations

- One computer and one database file; no sharing over a network
- No screen for adding users or changing passwords (demo accounts come from `config.py`)
- Dates use the computer's clock
- Orders are never hard-deleted (by design, for auditing)

See section 9 of the documentation for the full list.
