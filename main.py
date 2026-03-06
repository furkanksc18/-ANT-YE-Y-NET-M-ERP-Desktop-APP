#!/usr/bin/env python3
import os
import logging
from logging.handlers import RotatingFileHandler
 
from PySide6.QtWidgets import QApplication
 
from app.context import create_app_context
from app.db import DB_PATH
from app.qt.main_window import MainWindow
from app.qt.appearance.apply import apply_theme_settings
from app.qt.appearance.store import AppearanceStore, resolve_set

 
def _setup_logging() -> None:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

    logger = logging.getLogger()
    level_name = os.getenv("APP_LOG_LEVEL", "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)
    logger.setLevel(level)

    if not any(isinstance(h, RotatingFileHandler) for h in logger.handlers):
        handler = RotatingFileHandler(
            os.path.join(os.path.dirname(DB_PATH), "app.log"),
            maxBytes=2_000_000,
            backupCount=5,
            encoding="utf-8",
        )
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        logger.addHandler(handler)


if __name__ == "__main__":
    _setup_logging()

    context = create_app_context()

    app = QApplication([])
    try:
        store = AppearanceStore()
        state = store.load()
        ts = resolve_set(state, state.active_set_id)
        if ts is not None:
            apply_theme_settings(ts.settings)
    except Exception:
        pass
    win = MainWindow(context=context)
    win.show()
    app.exec()
