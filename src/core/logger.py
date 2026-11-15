"""
Centralized Application Logging.
Sets up logging to console and persistent file in data/logs/app.log.
"""
import logging
import sys
from pathlib import Path
from src.storage.paths import StoragePaths

_LOGGER_INITIALIZED = False

def setup_logger(name: str = "keuangan_mandiri") -> logging.Logger:
    """Configures application logger with both File and Stream handlers."""
    global _LOGGER_INITIALIZED
    logger = logging.getLogger(name)

    if _LOGGER_INITIALIZED and logger.handlers:
        return logger

    logger.setLevel(logging.DEBUG)
    formatter = logging.Formatter(
        fmt="[%(asctime)s] [%(levelname)s] [%(name)s:%(funcName)s:%(lineno)d] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # 1. Console Handler (INFO and above)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # 2. File Handler (DEBUG and above in data/logs/app.log)
    try:
        paths = StoragePaths().ensure()
        log_file = paths.logs_dir / "app.log"
        file_handler = logging.FileHandler(str(log_file), encoding="utf-8", mode="a")
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    except Exception as exc:
        print(f"[WARN] Failed to initialize file logger: {exc}", file=sys.stderr)

    _LOGGER_INITIALIZED = True
    return logger

app_logger = setup_logger()

def get_logger(module_name: str = None) -> logging.Logger:
    if module_name:
        return logging.getLogger(f"keuangan_mandiri.{module_name}")
    return app_logger
