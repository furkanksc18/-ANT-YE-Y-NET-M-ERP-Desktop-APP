from __future__ import annotations
import logging
import sqlite3
import re
from app.utils import normalize_date, parse_tl
from app.repositories.calisan_repo import CalisanRepository
from app.repositories.odeme_repo import OdemeRepository
from app.services.exceptions import DuplicateRecordError

logger = logging.getLogger(__name__)


class OdemeService:
    def __init__(self, calisan_repo: CalisanRepository | None = None, odeme_repo: OdemeRepository | None = None):
        self.calisan_repo = calisan_repo or CalisanRepository()
        self.odeme_repo = odeme_repo or OdemeRepository()

    def ekle(self, conn: sqlite3.Connection, tarih_in: str, calisan_ad: str, tur: str | None,
             aciklama: str | None, tutar_in: str, force: bool = False) -> int:
        tarih = normalize_date((tarih_in or '').strip())
        if not tarih or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", tarih):
            raise ValueError("Tarih geçersiz. Örn: 2025-12-18")
        if not calisan_ad or not calisan_ad.strip():
            raise ValueError("Çalışan bilgisi zorunludur.")
        if not (tur or '').strip():
            raise ValueError("Ödeme yöntemi zorunludur.")
        try:
            tutar = parse_tl((tutar_in or '').strip())
        except ValueError:
            raise ValueError("Tutar sayısal olmalı.")
        calisan = calisan_ad.strip()
        tur0 = (tur or '').strip() or None
        acik = (aciklama or '').strip() or None
        logger.debug("Ödeme ekle: tarih=%s calisan=%s tur=%s tutar=%s", tarih, calisan, tur0, tutar)
        # Determine policies
        include_desc = self._odemeler_index_includes_desc(conn)
        desc_required = self._desc_required_on_key_dup(conn)
        logger.debug("Ödeme ekle policy: include_desc_index=%s, desc_required=%s", include_desc, desc_required)
        try:
            cid = self.calisan_repo.ensure_exists(conn, calisan)
            # If description required on key-duplicate, enforce non-empty açıklama when base key exists
            if desc_required:
                key_dup = self.odeme_repo.exists_duplicate(conn, tarih, cid, tur0, tutar, None, include_desc=False)
                if key_dup and not acik:
                    logger.warning("Ödeme ekle reddedildi: açıklama zorunlu (tarih=%s calisan_id=%s tur=%s tutar=%s)", tarih, cid, tur0, tutar)
                    raise ValueError("Açıklama zorunludur (tarih/çalışan/yöntem/tutar aynı olduğunda).")
            if not force and self.odeme_repo.exists_duplicate(conn, tarih, cid, tur0, tutar, acik, include_desc):
                raise DuplicateRecordError("Benzer bir ödeme mevcut.")
            rid = self.odeme_repo.insert(conn, tarih, cid, tur0, acik, tutar)
            logger.info("Ödeme eklendi: id=%s tarih=%s calisan=%s tur=%s tutar=%s", rid, tarih, calisan, tur0, tutar)
            return rid
        except DuplicateRecordError:
            raise
        except Exception:
            logger.exception("Ödeme ekleme hatası")
            raise

    def bulk_ekle(self, conn: sqlite3.Connection, items: list[tuple[str, str, str | None, str | None, str]]) -> int:
        try:
            include_desc = self._odemeler_index_includes_desc(conn)
            desc_required = self._desc_required_on_key_dup(conn)
            logger.debug("Ödeme bulk insert start; items=%d, include_desc_index=%s, desc_required=%s", len(items), include_desc, desc_required)
            n = 0
            for (tarih_in, calisan_ad, tur, aciklama, tutar_in) in items:
                tarih = normalize_date((tarih_in or '').strip())
                if not tarih or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", tarih):
                    raise ValueError(f"Tarih geçersiz: {tarih_in}")
                if not calisan_ad or not calisan_ad.strip():
                    raise ValueError("Çalışan bilgisi zorunludur.")
                if not (tur or '').strip():
                    raise ValueError("Ödeme yöntemi zorunludur.")
                tutar = parse_tl((tutar_in or '').strip())
                cid = self.calisan_repo.ensure_exists(conn, calisan_ad.strip())
                acik = (aciklama or '').strip() or None
                if desc_required:
                    key_dup = self.odeme_repo.exists_duplicate(conn, tarih, cid, (tur or '').strip(), tutar, None, include_desc=False)
                    if key_dup and not acik:
                        logger.warning("Ödeme bulk satır reddedildi: açıklama zorunlu (tarih=%s calisan_id=%s tur=%s tutar=%s)", tarih, cid, (tur or '').strip(), tutar)
                        raise ValueError("Açıklama zorunludur (tarih/çalışan/yöntem/tutar aynı olduğunda).")
                self.odeme_repo.insert(conn, tarih, cid, (tur or '').strip(), acik, tutar)
                n += 1
            logger.info("Ödeme bulk eklendi: %d kayıt", n)
            return n
        except Exception:
            logger.exception("Ödeme bulk ekleme hatası")
            raise

    def guncelle(self, conn: sqlite3.Connection, rec_id: int, tarih_in: str, calisan_ad: str | None,
                 tur: str | None, aciklama: str | None, tutar_in: str) -> None:
        tarih = normalize_date((tarih_in or '').strip())
        if not tarih or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", tarih):
            raise ValueError("Tarih geçersiz.")
        try:
            tutar = parse_tl((tutar_in or '').strip())
        except ValueError:
            raise ValueError("Tutar sayısal olmalı.")
        calisan = (calisan_ad or '').strip() or None
        tur0 = (tur or '').strip() or None
        acik = (aciklama or '').strip() or None
        try:
            cid = None
            if calisan:
                cid = self.calisan_repo.ensure_exists(conn, calisan)
            self.odeme_repo.update(conn, rec_id, tarih, cid, tur0, acik, tutar)
            logger.info("Ödeme güncellendi: id=%s tarih=%s calisan=%s tur=%s tutar=%s", rec_id, tarih, calisan, tur0, tutar)
        except Exception:
            logger.exception("Ödeme güncelleme hatası")
            raise

    def sil_many(self, conn: sqlite3.Connection, ids: list[int]) -> None:
        try:
            self.odeme_repo.delete_many(conn, ids)
            logger.info("Ödeme silindi: %d kayıt", len(ids) if ids is not None else 0)
        except Exception:
            logger.exception("Ödeme silme hatası")
            raise

    def listele(self, conn: sqlite3.Connection, start: str | None, end: str | None, worker: str | None):
        try:
            return self.odeme_repo.list_filtered(conn, start, end, worker)
        except Exception:
            logger.exception("Ödeme listeleme hatası")
            raise

    def get_by_id(self, conn: sqlite3.Connection, rec_id: int):
        try:
            return self.odeme_repo.get_by_id(conn, rec_id)
        except Exception:
            logger.exception("Ödeme kayıt okuma hatası")
            raise

    # --- internal helpers ---
    def _odemeler_index_includes_desc(self, conn: sqlite3.Connection) -> bool:
        try:
            cur = conn.cursor()
            cur.execute("SELECT name FROM sqlite_master WHERE type='index' AND name='idx_odemeler_uniq_desc'")
            return cur.fetchone() is not None
        except sqlite3.Error:
            return False

    def _desc_required_on_key_dup(self, conn: sqlite3.Connection) -> bool:
        try:
            cur = conn.cursor()
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='app_settings'")
            if cur.fetchone() is None:
                return False
            cur.execute("SELECT value FROM app_settings WHERE key='odeme_desc_required_on_key_dup'")
            row = cur.fetchone()
            return (row and str(row[0]) == '1')
        except sqlite3.Error:
            return False
