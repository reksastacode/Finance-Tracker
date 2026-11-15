"""
Main Application Entry Point.
Keuangan Mandiri - Personal Finance Tracker
Built with PySide6, Python, and Event-Driven MVVM Architecture.
Features:
- Global Uncaught Exception Handling & System Logging
- Input Validation & Role-Based Access Control (RBAC)
- Graceful Crash Recovery Dialog
"""
import sys
import os

# Ensure project root is in sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtWidgets import QApplication, QDialog
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont

from src.core.logger import get_logger, setup_logger
from src.core.auth import auth_manager
from src.database.db_manager import get_db
from src.views.main_window import MainWindow
from src.views.components.login_dialog import LoginDialog
from src.views.components.error_dialog import GlobalErrorDialog

logger = setup_logger()


def handle_global_exception(exc_type, exc_value, exc_tb):
    """
    Catches uncaught exceptions globally across the application,
    logs full trace to data/logs/app.log, and presents a graceful error dialog.
    """
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_tb)
        return

    logger.critical("Uncaught Exception captured by Global Handler:", exc_info=(exc_type, exc_value, exc_tb))

    app = QApplication.instance()
    if app:
        try:
            dlg = GlobalErrorDialog(exc_type, exc_value, exc_tb)
            dlg.exec()
        except Exception as err:
            logger.critical(f"Failed to display GlobalErrorDialog: {err}")
    else:
        sys.__excepthook__(exc_type, exc_value, exc_tb)


def main():
    # Install global exception hook
    sys.excepthook = handle_global_exception

    # Enable high-DPI scaling
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )

    app = QApplication(sys.argv)
    app.setApplicationName("Keuangan Mandiri")
    app.setApplicationDisplayName("Keuangan Mandiri")

    # Set base font
    font = QFont("Segoe UI", 10)
    font.setStyleHint(QFont.SansSerif)
    app.setFont(font)

    # Initialize Database & seed standard tables/users
    get_db()

    # Authentication flow
    if "--no-login" not in sys.argv:
        login_dlg = LoginDialog()
        if login_dlg.exec() != QDialog.Accepted:
            # User canceled or closed login window
            sys.exit(0)
    else:
        auth_manager.login("admin", "admin123")

    logger.info("Starting MainWindow shell...")
    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
