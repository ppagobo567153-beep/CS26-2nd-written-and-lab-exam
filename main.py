"""Entry point: run `python main.py` to start the Cafeteria Log System."""
import sys

from PyQt6.QtWidgets import QApplication, QMessageBox

import config
from database import Database, StorageError
from gui import MainWindow
from services import Services


def main():
    app = QApplication(sys.argv)
    services = Services(Database(config.DB_PATH))
    try:
        services.prepare(with_demo_data=True)
    except StorageError as problem:
        QMessageBox.critical(None, "Cannot start", str(problem))
        return 1
    window = MainWindow(services)
    window.show()
    code = app.exec()
    services.db.close()
    return code


if __name__ == "__main__":
    sys.exit(main())
