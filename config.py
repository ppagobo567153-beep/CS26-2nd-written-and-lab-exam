"""Settings shared by the whole program."""
from pathlib import Path

APP_TITLE = "Cafeteria Log System"
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "cafeteria.db"

CATEGORIES = ["Bundle", "Standalone", "Beverage", "Snack"]
MAX_QTY = 999
MAX_NAME_LENGTH = 60

# Accounts created the first time the database is empty (demo data only).
DEMO_USERS = [
    ("tindera1", "demo123", "tindera"),
    ("tindera2", "demo456", "tindera"),
    ("supervisor", "admin123", "supervisor"),
]

# Sample menu created only when the menu table is empty (demo data only).
SAMPLE_MENU = [
    ("Bundle", "Merienda Bundle", 60.0),
    ("Standalone", "Barbeque", 20.0),
    ("Beverage", "Green tea leaf", 35.0),
    ("Snack", "J.co donuts", 50.0),
    ("Snack", "Dunkin donuts", 50.0),
]
