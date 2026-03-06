from __future__ import annotations
import logging
import sqlite3
from app.repositories.calisan_repo import CalisanRepository
from app.repositories.harici_repo import HariciRepository

logger = logging.getLogger(__name__)


class HariciYevmiyeService:
    def __init__(self, calisan_repo: CalisanRepository | None = None, harici_repo: HariciRepository | None = None):
        self.calisan_repo = calisan_repo or CalisanRepository()
        self.harici_repo = harici_repo or HariciRepository()

    def ekle(self, conn: sqlite3.Connection, calisan_ad: str, yevmiye_sayisi: int) -> int:
        if not calisan_ad or not calisan_ad.strip():
            raise ValueError("Çalışan bilgisi zorunludur.")
        try:
            sayi = int(yevmiye_sayisi)
        except Exception:
            raise ValueError("Yevmiye Sayısı pozitif bir tam sayı olmalıdır.")
        if sayi <= 0:
            raise ValueError("Yevmiye Sayısı pozitif bir tam sayı olmalıdır.")
        logger.debug("Harici yevmiye ekle: calisan=%s, sayi=%s", calisan_ad, sayi)
        try:
            cid = self.calisan_repo.ensure_exists(conn, calisan_ad.strip())
            rid = self.harici_repo.insert(conn, cid, sayi)
            logger.info("Harici yevmiye eklendi: id=%s, calisan=%s, sayi=%s", rid, calisan_ad.strip(), sayi)
            return rid
        except Exception:
            logger.exception("Harici yevmiye ekleme hatası")
            raise

    def guncelle(self, conn: sqlite3.Connection, rec_id: int, calisan_ad: str | None, yevmiye_sayisi: int) -> None:
        try:
            if yevmiye_sayisi is None:
                raise ValueError("Yevmiye Sayısı zorunludur.")
            sayi = int(yevmiye_sayisi)
            if sayi <= 0:
                raise ValueError
        except Exception:
            raise ValueError("Yevmiye Sayısı pozitif bir tam sayı olmalıdır.")
        try:
            cid = None
            if calisan_ad and calisan_ad.strip():
                cid = self.calisan_repo.ensure_exists(conn, calisan_ad.strip())
            self.harici_repo.update(conn, rec_id, cid, sayi)
            logger.info("Harici yevmiye güncellendi: id=%s, calisan=%s, sayi=%s", rec_id, (calisan_ad or '').strip() or None, sayi)
        except Exception:
            logger.exception("Harici yevmiye güncelleme hatası")
            raise

    def sil_many(self, conn: sqlite3.Connection, ids: list[int]) -> None:
        try:
            self.harici_repo.delete_many(conn, ids)
            logger.info("Harici yevmiye silindi: %d kayıt", len(ids) if ids is not None else 0)
        except Exception:
            logger.exception("Harici yevmiye silme hatası")
            raise

    def listele(self, conn: sqlite3.Connection, worker: str | None):
        try:
            return self.harici_repo.list_filtered(conn, worker)
        except Exception:
            logger.exception("Harici yevmiye listeleme hatası")
            raise

    def get_by_id(self, conn: sqlite3.Connection, rec_id: int):
        try:
            return self.harici_repo.get_by_id(conn, rec_id)
        except Exception:
            logger.exception("Harici yevmiye kayıt okuma hatası")
            raise
