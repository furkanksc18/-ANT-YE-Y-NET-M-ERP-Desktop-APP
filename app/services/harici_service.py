from __future__ import annotations
import logging
import sqlite3
from typing import Optional
from app.repositories.calisan_repo import CalisanRepository
from app.repositories.santiye_repo import SantiyeRepository
from app.repositories.harici_is_repo import HariciIsRepository
from app.utils import parse_tl
from app.services.exceptions import DuplicateRecordError

logger = logging.getLogger(__name__)


class HariciService:
    def __init__(self,
                 calisan_repo: CalisanRepository | None = None,
                 santiye_repo: SantiyeRepository | None = None,
                 harici_repo: HariciIsRepository | None = None):
        self.calisan_repo = calisan_repo or CalisanRepository()
        self.santiye_repo = santiye_repo or SantiyeRepository()
        self.harici_repo = harici_repo or HariciIsRepository()

    def _parse_float(self, s: Optional[str]) -> Optional[float]:
        if s is None:
            return None
        t = (str(s) or "").strip()
        if t == "":
            return None
        try:
            t2 = t.replace(" ", "").replace("%", "")
            t2 = t2.replace(".", "").replace(",", ".") if t2.count(",") == 1 and t2.count(".") > 1 else t2.replace(",", ".")
            return float(t2)
        except Exception:
            raise ValueError("Sayısal alanlar geçersiz")

    def _harici_index_includes_desc(self, conn: sqlite3.Connection) -> bool:
        try:
            cur = conn.cursor()
            cur.execute("SELECT name FROM sqlite_master WHERE type='index' AND name='idx_harici_isler_uniq_desc'")
            return cur.fetchone() is not None
        except sqlite3.Error:
            return False

    def _desc_required_on_key_dup(self, conn: sqlite3.Connection) -> bool:
        try:
            cur = conn.cursor()
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='app_settings'")
            if cur.fetchone() is None:
                return False
            cur.execute("SELECT value FROM app_settings WHERE key='harici_desc_required_on_key_dup'")
            row = cur.fetchone()
            return (row and str(row[0]) == '1')
        except sqlite3.Error:
            return False

    def ekle(self, conn: sqlite3.Connection, calisan_ad: str, santiye_ad: str | None,
             is_kalemi: str | None, aciklama: str | None, birim: str | None,
             metraj_txt: str | None, birim_fiyati_txt: str | None, force: bool = False) -> int:
        if not calisan_ad or not calisan_ad.strip():
            raise ValueError("Çalışan bilgisi zorunludur.")
        is_k = (is_kalemi or "").strip()
        if not is_k:
            raise ValueError("İş Kalemi zorunludur.")
        bir = (birim or "").strip() or None
        acik = (aciklama or "").strip() or None
        sid = None
        try:
            cid = self.calisan_repo.ensure_exists(conn, calisan_ad.strip())
            if santiye_ad and santiye_ad.strip():
                sid = self.santiye_repo.ensure_exists(conn, santiye_ad.strip())
            metraj = self._parse_float(metraj_txt)
            bfiyat = parse_tl(birim_fiyati_txt or "") if (birim_fiyati_txt and str(birim_fiyati_txt).strip() != "") else None
            include_desc = self._harici_index_includes_desc(conn)
            desc_required = self._desc_required_on_key_dup(conn)
            if desc_required:
                key_dup = self.harici_repo.exists_duplicate(conn, cid, sid, is_k, None, include_desc=False)
                if key_dup and not acik:
                    raise ValueError("Açıklama zorunludur (çalışan/şantiye/iş kalemi aynı olduğunda).")
            if not force and self.harici_repo.exists_duplicate(conn, cid, sid, is_k, acik, include_desc):
                raise DuplicateRecordError("Benzer bir kayıt mevcut.")
            rid = self.harici_repo.insert(conn, cid, sid, is_k, acik, bir, metraj, bfiyat)
            logger.info("Harici iş eklendi: id=%s calisan=%s santiye=%s is_kalemi=%s", rid, calisan_ad, santiye_ad, is_k)
            return rid
        except Exception:
            logger.exception("Harici iş ekleme hatası")
            raise

    def guncelle(self, conn: sqlite3.Connection, rec_id: int, calisan_ad: str | None, santiye_ad: str | None,
                 is_kalemi: str | None, aciklama: str | None, birim: str | None,
                 metraj_txt: str | None, birim_fiyati_txt: str | None) -> None:
        is_k = (is_kalemi or "").strip() or None
        acik = (aciklama or "").strip() or None
        bir = (birim or "").strip() or None
        try:
            cid = None
            if calisan_ad and calisan_ad.strip():
                cid = self.calisan_repo.ensure_exists(conn, calisan_ad.strip())
            sid = None
            if santiye_ad and santiye_ad.strip():
                sid = self.santiye_repo.ensure_exists(conn, santiye_ad.strip())
            metraj = self._parse_float(metraj_txt)
            bfiyat = parse_tl(birim_fiyati_txt or "") if (birim_fiyati_txt and str(birim_fiyati_txt).strip() != "") else None
            self.harici_repo.update(conn, rec_id, cid, sid, is_k, acik, bir, metraj, bfiyat)
            logger.info("Harici iş güncellendi: id=%s", rec_id)
        except Exception:
            logger.exception("Harici iş güncelleme hatası")
            raise

    def sil_many(self, conn: sqlite3.Connection, ids: list[int]) -> None:
        try:
            self.harici_repo.delete_many(conn, ids)
            logger.info("Harici iş silindi: %d kayıt", len(ids) if ids is not None else 0)
        except Exception:
            logger.exception("Harici iş silme hatası")
            raise

    def listele(self, conn: sqlite3.Connection, worker: str | None, site: str | None):
        try:
            rows = self.harici_repo.list_filtered(conn, worker, site)
            try:
                logger.info("Harici iş liste: worker=%s site=%s count=%d", worker, site, len(rows))
            except Exception:
                pass
            return rows
        except Exception:
            logger.exception("Harici iş listeleme hatası")
            raise

    def get_by_id(self, conn: sqlite3.Connection, rec_id: int):
        try:
            row = self.harici_repo.get_by_id(conn, rec_id)
            try:
                logger.debug("Harici iş get_by_id: id=%s found=%s", rec_id, bool(row))
            except Exception:
                pass
            return row
        except Exception:
            logger.exception("Harici iş kayıt okuma hatası")
            raise
