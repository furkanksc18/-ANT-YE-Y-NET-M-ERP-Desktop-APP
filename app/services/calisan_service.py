from __future__ import annotations
import logging
import sqlite3
from app.repositories.calisan_repo import CalisanRepository
from app.repositories.yevmiye_repo import YevmiyeRepository
from app.repositories.odeme_repo import OdemeRepository
from app.repositories.harici_repo import HariciRepository
from app.utils import parse_tl

logger = logging.getLogger(__name__)


class CalisanService:
    def __init__(self,
                 calisan_repo: CalisanRepository | None = None,
                 yevmiye_repo: YevmiyeRepository | None = None,
                 odeme_repo: OdemeRepository | None = None,
                 harici_repo: HariciRepository | None = None):
        self.calisan_repo = calisan_repo or CalisanRepository()
        self.yevmiye_repo = yevmiye_repo or YevmiyeRepository()
        self.odeme_repo = odeme_repo or OdemeRepository()
        self.harici_repo = harici_repo or HariciRepository()

    def list_all(self, conn: sqlite3.Connection):
        rows = self.calisan_repo.list_all(conn)
        logger.debug("Çalışan listesi alındı: %d kayıt", len(rows) if rows is not None else 0)
        return rows

    def list_names(self, conn: sqlite3.Connection):
        names = self.calisan_repo.list_names(conn)
        logger.debug("Çalışan isimleri alındı: %d adet", len(names) if names is not None else 0)
        return names

    def get_by_id(self, conn: sqlite3.Connection, cid: int):
        rec = self.calisan_repo.get_by_id(conn, cid)
        logger.debug("Çalışan getirildi: id=%s, bulundu=%s", cid, rec is not None)
        return rec

    def ekle(self, conn: sqlite3.Connection, ad: str, unvan: str, fiyat_txt: str | None) -> int:
        if not ad or not ad.strip():
            raise ValueError("Ad zorunludur.")
        if not unvan or not unvan.strip():
            raise ValueError("Unvan zorunludur.")
        fiyat = None
        if fiyat_txt:
            try:
                fiyat = parse_tl(fiyat_txt)
            except ValueError:
                raise ValueError("Yevmiye Fiyatı sayısal olmalı.")
        try:
            rid = self.calisan_repo.insert(conn, ad.strip(), unvan.strip(), fiyat)
            logger.info("Çalışan eklendi: id=%s, ad=%s, unvan=%s, fiyat=%s", rid, ad.strip(), unvan.strip(), fiyat)
            return rid
        except Exception:
            logger.exception("Çalışan ekleme hatası")
            raise

    def guncelle(self, conn: sqlite3.Connection, cid: int, ad: str, unvan: str, fiyat_txt: str | None) -> None:
        if not ad or not ad.strip():
            raise ValueError("Ad zorunludur.")
        if not unvan or not unvan.strip():
            raise ValueError("Unvan zorunludur.")
        fiyat = None
        if fiyat_txt:
            try:
                fiyat = parse_tl(fiyat_txt)
            except ValueError:
                raise ValueError("Yevmiye Fiyatı sayısal olmalı.")
        try:
            self.calisan_repo.update(conn, cid, ad.strip(), unvan.strip(), fiyat)
            logger.info("Çalışan güncellendi: id=%s, ad=%s, unvan=%s, fiyat=%s", cid, ad.strip(), unvan.strip(), fiyat)
        except Exception:
            logger.exception("Çalışan güncelleme hatası")
            raise

    def sil(self, conn: sqlite3.Connection, cid: int) -> None:
        try:
            # İlişki kontrolleri
            cnt_y = self.yevmiye_repo.count_for_employee(conn, cid)
            cnt_o = self.odeme_repo.count_for_employee(conn, cid)
            try:
                cnt_h = self.harici_repo.count_for_employee(conn, cid)
            except Exception:
                cnt_h = 0
            if (cnt_y or 0) > 0 or (cnt_o or 0) > 0 or (cnt_h or 0) > 0:
                raise ValueError("Bu çalışan mevcut kayıtlarla ilişkili. Silme işlemi iptal edildi.")
            self.calisan_repo.delete(conn, cid)
            logger.info("Çalışan silindi: id=%s", cid)
        except ValueError:
            raise
        except Exception:
            logger.exception("Çalışan silme hatası")
            raise
