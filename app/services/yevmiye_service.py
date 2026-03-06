from __future__ import annotations
import logging
import sqlite3
import re
from app.utils import normalize_date, parse_tl
from app.repositories.calisan_repo import CalisanRepository
from app.repositories.yevmiye_repo import YevmiyeRepository
from app.repositories.santiye_repo import SantiyeRepository
from app.services.exceptions import DuplicateRecordError

logger = logging.getLogger(__name__)

class YevmiyeService:
    def __init__(self,
                 calisan_repo: CalisanRepository | None = None,
                 yevmiye_repo: YevmiyeRepository | None = None,
                 santiye_repo: SantiyeRepository | None = None):
        self.calisan_repo = calisan_repo or CalisanRepository()
        self.yevmiye_repo = yevmiye_repo or YevmiyeRepository()
        self.santiye_repo = santiye_repo or SantiyeRepository()

    def ekle(self, conn: sqlite3.Connection, tarih_in: str, calisan_ad: str, santiye_ad: str | None,
             yevmiye_in: str, aciklama: str | None, force: bool = False) -> int:
        tarih = normalize_date((tarih_in or '').strip())
        if not tarih or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", tarih):
            raise ValueError("Tarih geçersiz. Örn: 2025-12-18")
        if not calisan_ad or not calisan_ad.strip():
            raise ValueError("Çalışan bilgisi zorunludur.")
        # Not: yevmiye değeri tabloya artık yazılmıyor; calisanlar.yevmiye_fiyati üzerinden hesaplanır.
        santiye = (santiye_ad or '').strip() or None
        acik = (aciklama or '').strip() or None
        logger.debug("Yevmiye ekle: tarih=%s calisan=%s santiye=%s yevmiye_txt=%s", tarih, calisan_ad, santiye, (yevmiye_in or '').strip())
        # policies
        include_desc = self._yevmiye_index_includes_desc(conn)
        desc_required = self._desc_required_on_key_dup(conn)
        logger.debug("Yevmiye ekle policy: include_desc_index=%s, desc_required=%s", include_desc, desc_required)
        try:
            cid = self.calisan_repo.ensure_exists(conn, calisan_ad.strip())
            sid = None
            if santiye:
                sid = self.santiye_repo.ensure_exists(conn, santiye)
            # If description required on key-duplicate, enforce non-empty açıklama when base key exists
            if desc_required:
                key_dup = self.yevmiye_repo.exists_duplicate(conn, tarih, cid, sid, None, include_desc=False)
                if key_dup and not acik:
                    raise ValueError("Açıklama zorunludur (tarih/çalışan/şantiye aynı olduğunda).")
            if not force and self.yevmiye_repo.exists_duplicate(conn, tarih, cid, sid, acik, include_desc):
                raise DuplicateRecordError("Benzer bir kayıt mevcut.")
            rid = self.yevmiye_repo.insert(conn, tarih, cid, sid, acik)
            logger.info("Yevmiye eklendi: id=%s tarih=%s calisan=%s santiye=%s", rid, tarih, calisan_ad, santiye)
            return rid
        except DuplicateRecordError:
            raise
        except Exception:
            logger.exception("Yevmiye ekleme hatası")
            raise

    def bulk_ekle(self, conn: sqlite3.Connection, items: list[tuple[str, str, str | None, str, str | None]]) -> int:
        try:
            include_desc = self._yevmiye_index_includes_desc(conn)
            desc_required = self._desc_required_on_key_dup(conn)
            logger.debug("Yevmiye bulk insert start; items=%d, include_desc_index=%s, desc_required=%s", len(items), include_desc, desc_required)
            n = 0
            for (tarih_in, calisan_ad, santiye_ad, yevmiye_in, aciklama) in items:
                tarih = normalize_date((tarih_in or '').strip())
                if not tarih or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", tarih):
                    raise ValueError(f"Tarih geçersiz: {tarih_in}")
                if not calisan_ad or not calisan_ad.strip():
                    raise ValueError("Çalışan bilgisi zorunludur.")
                santiye = (santiye_ad or '').strip() or None
                acik = (aciklama or '').strip() or None
                cid = self.calisan_repo.ensure_exists(conn, calisan_ad.strip())
                sid = None
                if santiye:
                    sid = self.santiye_repo.ensure_exists(conn, santiye)
                if desc_required:
                    key_dup = self.yevmiye_repo.exists_duplicate(conn, tarih, cid, sid, None, include_desc=False)
                    if key_dup and not acik:
                        raise ValueError("Açıklama zorunludur (tarih/çalışan/şantiye aynı olduğunda).")
                self.yevmiye_repo.insert(conn, tarih, cid, sid, acik)
                n += 1
            logger.info("Yevmiye bulk eklendi: %d kayıt", n)
            return n
        except Exception:
            logger.exception("Yevmiye bulk ekleme hatası")
            raise

    def guncelle(self, conn: sqlite3.Connection, rec_id: int, tarih_in: str, calisan_ad: str | None,
                 santiye_ad: str | None, yevmiye_in: str, aciklama: str | None) -> None:
        tarih = normalize_date((tarih_in or '').strip())
        if not tarih or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", tarih):
            raise ValueError("Tarih geçersiz.")
        # yevmiye artık tabloya yazılmıyor
        santiye = (santiye_ad or '').strip() or None
        acik = (aciklama or '').strip() or None
        try:
            cid = None
            if calisan_ad:
                cid = self.calisan_repo.ensure_exists(conn, calisan_ad.strip())
            sid = None
            if santiye:
                sid = self.santiye_repo.ensure_exists(conn, santiye)
            self.yevmiye_repo.update(conn, rec_id, tarih, cid, sid, acik)
            logger.info("Yevmiye güncellendi: id=%s tarih=%s calisan=%s santiye=%s", rec_id, tarih, calisan_ad, santiye)
        except Exception:
            logger.exception("Yevmiye güncelleme hatası")
            raise

    def sil_many(self, conn: sqlite3.Connection, ids: list[int]) -> None:
        try:
            self.yevmiye_repo.delete_many(conn, ids)
            logger.info("Yevmiye silindi: %d kayıt", len(ids) if ids is not None else 0)
        except Exception:
            logger.exception("Yevmiye silme hatası")
            raise

    def listele(self, conn: sqlite3.Connection, start: str | None, end: str | None, worker: str | None, site: str | None):
        try:
            return self.yevmiye_repo.list_filtered(conn, start, end, worker, site)
        except Exception:
            logger.exception("Yevmiye listeleme hatası")
            raise

    def get_by_id(self, conn: sqlite3.Connection, rec_id: int):
        try:
            return self.yevmiye_repo.get_by_id(conn, rec_id)
        except Exception:
            logger.exception("Yevmiye kayıt okuma hatası")
            raise

    # --- internal helpers ---
    def _yevmiye_index_includes_desc(self, conn: sqlite3.Connection) -> bool:
        try:
            cur = conn.cursor()
            # check either possible table-based index names
            cur.execute("SELECT name FROM sqlite_master WHERE type='index' AND (name='idx_yevmiyeler_uniq_desc' OR name='idx_yevmiye_uniq_desc')")
            return cur.fetchone() is not None
        except sqlite3.Error:
            return False

    def _desc_required_on_key_dup(self, conn: sqlite3.Connection) -> bool:
        try:
            cur = conn.cursor()
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='app_settings'")
            if cur.fetchone() is None:
                return False
            cur.execute("SELECT value FROM app_settings WHERE key='yevmiye_desc_required_on_key_dup'")
            row = cur.fetchone()
            return (row and str(row[0]) == '1')
        except sqlite3.Error:
            return False
