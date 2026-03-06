from __future__ import annotations
import logging
import sqlite3
from app.repositories.santiye_repo import SantiyeRepository

logger = logging.getLogger(__name__)


class SantiyeService:
    def __init__(self, santiye_repo: SantiyeRepository | None = None):
        self.santiye_repo = santiye_repo or SantiyeRepository()

    def list_names(self, conn: sqlite3.Connection):
        return self.santiye_repo.list_names(conn)

    def ekle(self, conn: sqlite3.Connection, ad: str) -> int | None:
        if not ad or not ad.strip():
            raise ValueError("Şantiye adı zorunludur.")
        try:
            rid = self.santiye_repo.ensure_exists(conn, ad.strip())
            return rid
        except Exception:
            logger.exception("Şantiye ekleme hatası")
            raise
