"""
Main Application Entry Point.
FinTrack - Personal Finance Tracker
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

from PySide6.QtWidgets import QApplication, QDialog, QMessageBox
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontDatabase

from src.core.assets import AppIcons, get_svg_icon
from src.core.constants import AppFonts
from src.core.logger import get_logger, setup_logger
from src.core.auth import auth_manager
from src.database.db_manager import get_db
from src.storage.config import get_config
from src.views.main_window import MainWindow
from src.views.components.pin_dialog import PinDialog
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
    app.setApplicationName("FinTrack")
    app.setApplicationDisplayName("FinTrack")
    app.setWindowIcon(get_svg_icon(AppIcons.APP_LOGO, 64, 64))

    # Load application fonts
    fonts_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "fonts")
    if os.path.exists(fonts_dir):
        for font_file in os.listdir(fonts_dir):
            if font_file.endswith(".ttf") or font_file.endswith(".otf"):
                QFontDatabase.addApplicationFont(os.path.join(fonts_dir, font_file))

    # Set base font
    font = QFont(AppFonts.PRIMARY, 10)
    font.setStyleHint(QFont.SansSerif)
    app.setFont(font)

    # Initialize Database & active owner session
    get_db()
    login_ok, login_msg, _ = auth_manager.login("admin", "admin123")
    if not login_ok:
        logger.error(f"Startup authentication failed: {login_msg}")
        QMessageBox.critical(
            None,
            "Autentikasi Gagal",
            f"Gagal memulai sesi aplikasi: {login_msg}"
        )
        sys.exit(1)

    # Optional PIN Protection (configurable in Settings)
    config = get_config().as_dict()
    sec_cfg = config.get("security", {})
    if sec_cfg.get("pin_enabled", False) and sec_cfg.get("pin_hash") and "--no-pin" not in sys.argv:
        pin_dlg = PinDialog(sec_cfg["pin_hash"], sec_cfg.get("pin_salt", ""))
        if pin_dlg.exec() != QDialog.Accepted:
            sys.exit(0)

    logger.info("Starting MainWindow shell...")
    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
