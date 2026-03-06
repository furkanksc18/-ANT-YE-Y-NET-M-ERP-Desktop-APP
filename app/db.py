import os
import sqlite3
import logging
from datetime import datetime
import sys
from pathlib import Path

# Proje kökü / çalıştırılabilir dizini ve DB yolu
# - Paketlenmiş (PyInstaller) ikili çalışırken: sys.executable'ın dizini
# - Kaynaktan çalışırken: proje kökü (bu dosyanın iki üstü)
if getattr(sys, "frozen", False):
    EXEC_DIR = Path(sys.executable).resolve().parent
else:
    EXEC_DIR = Path(__file__).resolve().parents[1]

DB_PATH = str(EXEC_DIR / "yevmiye.db")
logger = logging.getLogger(__name__)

def ensure_schema(conn: sqlite3.Connection) -> None:
    from app.migrations import ensure_schema_version_table

    ensure_schema_version_table(conn)

