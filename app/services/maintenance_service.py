import os
import sqlite3
import logging
from datetime import datetime, timedelta
from app.db import DB_PATH
from app.migrations import apply_pending_migrations, cleanup_backup_tables

logger = logging.getLogger(__name__)


class MaintenanceService:
    def backup_db(self, conn: sqlite3.Connection) -> str:
        logger.debug("Backup start")
        base_dir = os.path.dirname(DB_PATH)
        bdir = os.path.join(base_dir, "YedekVeritabanı")
        os.makedirs(bdir, exist_ok=True)
        ts = datetime.now().strftime("%Y.%m.%d-%H.%M")
        dst = os.path.join(bdir, f"yevmiye-{ts}.db")
        try:
            try:
                conn.execute("PRAGMA wal_checkpoint(FULL)")
            except Exception:
                logger.warning("wal_checkpoint(FULL) failed before backup", exc_info=True)
            try:
                with sqlite3.connect(dst) as bconn:
                    bconn.execute("PRAGMA foreign_keys = ON")
                    fk_value = bconn.execute("PRAGMA foreign_keys").fetchone()[0]
                    if int(fk_value) != 1:
                        raise RuntimeError("Foreign key enforcement could not be enabled.")
                    conn.backup(bconn)
            except Exception:
                logger.exception("SQLite backup API failed")
                raise
            try:
                # Prefer policy from app_settings; fall back to env/count based cleanup
                try:
                    self.cleanup_backups_policy(conn)
                except Exception:
                    max_keep = 50
                    try:
                        max_keep = int(os.getenv("APP_BACKUP_MAX_KEEP", str(max_keep)))
                    except Exception:
                        pass
                    self.cleanup_backups(max_keep=max_keep)
            except Exception:
                logger.warning("Backup cleanup failed", exc_info=True)
            logger.info("Database backup created at %s", dst)
            return dst
        except Exception:
            logger.exception("Database backup failed")
            raise

    def cleanup_backups(self, max_keep: int = 50) -> int:
        logger.debug("Cleanup backups start; max_keep=%s", max_keep)
        base_dir = os.path.dirname(DB_PATH)
        bdir = os.path.join(base_dir, "YedekVeritabanı")
        if not os.path.isdir(bdir):
            return 0
        items: list[tuple[float, str]] = []
        for name in os.listdir(bdir):
            if name.startswith("yevmiye-") and name.endswith(".db"):
                p = os.path.join(bdir, name)
                try:
                    m = os.path.getmtime(p)
                except Exception:
                    continue
                items.append((m, p))
        if len(items) <= max_keep:
            return 0
        items.sort(key=lambda t: t[0], reverse=True)
        removed = 0
        for _, p in items[max_keep:]:
            try:
                os.remove(p)
                removed += 1
            except Exception:
                logger.warning("Failed to remove old backup: %s", p, exc_info=True)
        if removed:
            logger.info("Removed %d old backup file(s)", removed)
        return removed

    def _read_setting(self, conn: sqlite3.Connection, key: str) -> str | None:
        try:
            cur = conn.cursor()
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='app_settings'")
            if cur.fetchone() is None:
                return None
            cur.execute("SELECT value FROM app_settings WHERE key=?", (key,))
            row = cur.fetchone()
            return row[0] if row else None
        except sqlite3.Error:
            return None

    def _write_setting(self, conn: sqlite3.Connection, key: str, value: str) -> None:
        cur = conn.cursor()
        cur.execute("CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        cur.execute("INSERT INTO app_settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))

    def get_backup_policy(self, conn: sqlite3.Connection) -> dict:
        mode = self._read_setting(conn, "backup_policy_mode") or "count"
        max_keep_s = self._read_setting(conn, "backup_max_keep") or "50"
        max_age_s = self._read_setting(conn, "backup_max_age_days") or ""
        try:
            max_keep = int(max_keep_s) if (max_keep_s or "").strip() != "" else None
        except Exception:
            max_keep = None
        try:
            max_age_days = int(max_age_s) if (max_age_s or "").strip() != "" else None
        except Exception:
            max_age_days = None
        return {"mode": mode, "max_keep": max_keep, "max_age_days": max_age_days}

    def set_backup_policy(self, conn: sqlite3.Connection, mode: str, max_keep: int | None, max_age_days: int | None) -> None:
        if mode not in ("off", "count", "age", "and", "or"):
            raise ValueError("Geçersiz politika modu")
        self._write_setting(conn, "backup_policy_mode", mode)
        self._write_setting(conn, "backup_max_keep", "" if max_keep is None else str(max_keep))
        self._write_setting(conn, "backup_max_age_days", "" if max_age_days is None else str(max_age_days))

    def cleanup_backups_policy(self, conn: sqlite3.Connection) -> int:
        pol = self.get_backup_policy(conn)
        mode = pol.get("mode") or "off"
        max_keep = pol.get("max_keep")
        max_age_days = pol.get("max_age_days")
        base_dir = os.path.dirname(DB_PATH)
        bdir = os.path.join(base_dir, "YedekVeritabanı")
        if not os.path.isdir(bdir) or mode == "off":
            logger.debug("Backup policy cleanup skipped (mode=%s)", mode)
            return 0
        items: list[tuple[float, str]] = []
        for name in os.listdir(bdir):
            if name.startswith("yevmiye-") and name.endswith(".db"):
                p = os.path.join(bdir, name)
                try:
                    m = os.path.getmtime(p)
                except Exception:
                    continue
                items.append((m, p))
        if not items:
            return 0
        items.sort(key=lambda t: t[0], reverse=True)
        now = datetime.now().timestamp()
        by_count: set[str] = set()
        by_age: set[str] = set()
        if isinstance(max_keep, int) and max_keep >= 0:
            for _, p in items[max_keep:]:
                by_count.add(p)
        if isinstance(max_age_days, int) and max_age_days >= 0:
            threshold = now - (max_age_days * 86400)
            for m, p in items:
                if m < threshold:
                    by_age.add(p)
        to_remove: set[str]
        if mode == "count":
            to_remove = by_count
        elif mode == "age":
            to_remove = by_age
        elif mode == "and":
            to_remove = by_count & by_age
        elif mode == "or":
            to_remove = by_count | by_age
        else:
            to_remove = set()
        removed = 0
        for p in to_remove:
            try:
                os.remove(p)
                removed += 1
            except Exception:
                logger.warning("Failed to remove backup: %s", p, exc_info=True)
        if removed:
            logger.info("Backup policy cleanup removed %d file(s) [mode=%s, keep=%s, age_days=%s]", removed, mode, max_keep, max_age_days)
        else:
            logger.debug("Backup policy cleanup removed 0 files [mode=%s]", mode)
        return removed

    def list_backups(self) -> list[dict]:
        base_dir = os.path.dirname(DB_PATH)
        bdir = os.path.join(base_dir, "YedekVeritabanı")
        out: list[dict] = []
        if not os.path.isdir(bdir):
            return out
        for name in os.listdir(bdir):
            if name.startswith("yevmiye-") and name.endswith(".db"):
                p = os.path.join(bdir, name)
                try:
                    m = os.path.getmtime(p)
                    s = os.path.getsize(p)
                except Exception:
                    continue
                out.append({
                    "name": name,
                    "path": p,
                    "mtime": m,
                    "size": s,
                    "datetime": datetime.fromtimestamp(m).strftime("%Y-%m-%d %H:%M"),
                })
        out.sort(key=lambda d: d["mtime"], reverse=True)
        return out

    def get_unique_indexes_enabled(self, conn: sqlite3.Connection) -> bool:
        v = self._read_setting(conn, "unique_indexes_enabled")
        if v is not None:
            return v == "1"
        # Fallback: inspect existing indexes
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='index'")
        names = {r[0] for r in cur.fetchall()}
        exists = any(n in names for n in ("idx_yevmiyeler_uniq", "idx_yevmiye_uniq")) and ("idx_odemeler_uniq" in names)
        return exists

    def set_unique_indexes_enabled(self, conn: sqlite3.Connection, enabled: bool) -> None:
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='yevmiyeler'")
        ytable = 'yevmiyeler' if cur.fetchone() is not None else None
        if ytable is None:
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='yevmiye'")
            if cur.fetchone() is not None:
                ytable = 'yevmiye'
        if enabled:
            try:
                if ytable:
                    cur.execute(f'CREATE UNIQUE INDEX IF NOT EXISTS idx_{ytable}_uniq ON {ytable}("Tarih", calisan_id, COALESCE("Şantiye",""))')
                cur.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_odemeler_uniq ON odemeler("Tarih", calisan_id, COALESCE("Ödeme Yöntemi",""), "Tutar")')
                self._write_setting(conn, "unique_indexes_enabled", "1")
            except sqlite3.Error:
                logger.exception("Unique indeksleri etkinleştirme başarısız")
                raise
        else:
            try:
                # Drop both possible yevmiye index names
                for idx in ("idx_yevmiyeler_uniq", "idx_yevmiye_uniq", "idx_odemeler_uniq"):
                    try:
                        cur.execute(f"DROP INDEX IF EXISTS {idx}")
                    except sqlite3.Error:
                        pass
                self._write_setting(conn, "unique_indexes_enabled", "0")
            except sqlite3.Error:
                logger.exception("Unique indeksleri devre dışı bırakma başarısız")
                raise

    def get_unique_indexes_state(self, conn: sqlite3.Connection) -> dict:
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='yevmiyeler'")
        ytable = 'yevmiyeler' if cur.fetchone() is not None else None
        if ytable is None:
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='yevmiye'")
            if cur.fetchone() is not None:
                ytable = 'yevmiye'
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='odemeler'")
        has_odemeler = cur.fetchone() is not None
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='harici_isler'")
        has_harici = cur.fetchone() is not None
        cur.execute("SELECT name FROM sqlite_master WHERE type='index'")
        names = {r[0] for r in cur.fetchall()}
        y_enabled = any(n in names for n in ("idx_yevmiyeler_uniq", "idx_yevmiye_uniq", "idx_yevmiyeler_uniq_desc", "idx_yevmiye_uniq_desc"))
        o_enabled = ("idx_odemeler_uniq" in names) or ("idx_odemeler_uniq_desc" in names)
        o_include_desc = "idx_odemeler_uniq_desc" in names
        y_include_desc = any(n in names for n in ("idx_yevmiyeler_uniq_desc", "idx_yevmiye_uniq_desc"))
        h_enabled = ("idx_harici_isler_uniq" in names) or ("idx_harici_isler_uniq_desc" in names)
        h_include_desc = ("idx_harici_isler_uniq_desc" in names)
        return {
            "y_table": ytable,
            "yevmiye_supported": ytable is not None,
            "yevmiye_enabled": y_enabled,
            "yevmiye_include_desc": y_include_desc,
            "odemeler_supported": has_odemeler,
            "odemeler_enabled": o_enabled,
            "odemeler_include_desc": o_include_desc,
            "harici_supported": has_harici,
            "harici_enabled": h_enabled,
            "harici_include_desc": h_include_desc,
        }

    def set_unique_indexes_state(self, conn: sqlite3.Connection, yevmiye_enabled: bool, odemeler_enabled: bool, odemeler_include_desc: bool = False, yevmiye_include_desc: bool = False, harici_enabled: bool = False, harici_include_desc: bool = False) -> None:
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='yevmiyeler'")
        ytable = 'yevmiyeler' if cur.fetchone() is not None else None
        if ytable is None:
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='yevmiye'")
            if cur.fetchone() is not None:
                ytable = 'yevmiye'
        try:
            # yevmiye side
            if ytable:
                # Drop both variants first
                for idx in (f"idx_{ytable}_uniq", f"idx_{ytable}_uniq_desc"):
                    try:
                        cur.execute(f"DROP INDEX IF EXISTS {idx}")
                    except sqlite3.Error:
                        pass
                if yevmiye_enabled:
                    if yevmiye_include_desc:
                        # Use santiye_id when available; if legacy yevmiye exists without santiye_id (unlikely after v5), fallback will fail silently
                        try:
                            cur.execute(f'PRAGMA table_info({ytable})')
                            cols = [r[1] for r in cur.fetchall()]
                            if 'santiye_id' in cols:
                                cur.execute(f'CREATE UNIQUE INDEX IF NOT EXISTS idx_{ytable}_uniq_desc ON {ytable}("Tarih", calisan_id, santiye_id, COALESCE("Açıklama",""))')
                            else:
                                cur.execute(f'CREATE UNIQUE INDEX IF NOT EXISTS idx_{ytable}_uniq_desc ON {ytable}("Tarih", calisan_id, COALESCE("Şantiye",""), COALESCE("Açıklama",""))')
                        except sqlite3.Error:
                            logger.warning("Creating yevmiye unique index with desc failed", exc_info=True)
                    else:
                        try:
                            cur.execute(f'PRAGMA table_info({ytable})')
                            cols = [r[1] for r in cur.fetchall()]
                            if 'santiye_id' in cols:
                                cur.execute(f'CREATE UNIQUE INDEX IF NOT EXISTS idx_{ytable}_uniq ON {ytable}("Tarih", calisan_id, santiye_id)')
                            else:
                                cur.execute(f'CREATE UNIQUE INDEX IF NOT EXISTS idx_{ytable}_uniq ON {ytable}("Tarih", calisan_id, COALESCE("Şantiye",""))')
                        except sqlite3.Error:
                            logger.warning("Creating yevmiye unique index failed", exc_info=True)
            # odemeler side
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='odemeler'")
            if cur.fetchone() is not None:
                # Drop both variants first
                for idx in ("idx_odemeler_uniq", "idx_odemeler_uniq_desc"):
                    try:
                        cur.execute(f'DROP INDEX IF EXISTS {idx}')
                    except sqlite3.Error:
                        pass
                if odemeler_enabled:
                    if odemeler_include_desc:
                        cur.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_odemeler_uniq_desc ON odemeler("Tarih", calisan_id, COALESCE("Ödeme Yöntemi",""), "Tutar", COALESCE("Açıklama",""))')
                        logger.info("Created odemeler unique index WITH description")
                    else:
                        cur.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_odemeler_uniq ON odemeler("Tarih", calisan_id, COALESCE("Ödeme Yöntemi",""), "Tutar")')
                        logger.info("Created odemeler unique index WITHOUT description")
            # harici_isler side
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='harici_isler'")
            if cur.fetchone() is not None:
                for idx in ("idx_harici_isler_uniq", "idx_harici_isler_uniq_desc"):
                    try:
                        cur.execute(f'DROP INDEX IF EXISTS {idx}')
                    except sqlite3.Error:
                        pass
                if harici_enabled:
                    if harici_include_desc:
                        cur.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_harici_isler_uniq_desc ON harici_isler(calisan_id, santiye_id, COALESCE("İş Kalemi",""), COALESCE("Açıklama",""))')
                        logger.info("Created harici_isler unique index WITH description")
                    else:
                        cur.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_harici_isler_uniq ON harici_isler(calisan_id, santiye_id, COALESCE("İş Kalemi",""))')
                        logger.info("Created harici_isler unique index WITHOUT description")
            # persist preferences
            self._write_setting(conn, "unique_idx_yev", "1" if yevmiye_enabled else "0")
            self._write_setting(conn, "unique_idx_yev_with_desc", "1" if (yevmiye_enabled and yevmiye_include_desc) else "0")
            self._write_setting(conn, "unique_idx_odeme", "1" if odemeler_enabled else "0")
            self._write_setting(conn, "unique_idx_odeme_with_desc", "1" if (odemeler_enabled and odemeler_include_desc) else "0")
            self._write_setting(conn, "unique_idx_harici", "1" if harici_enabled else "0")
            self._write_setting(conn, "unique_idx_harici_with_desc", "1" if (harici_enabled and harici_include_desc) else "0")
        except sqlite3.Error:
            logger.exception("Unique indeks durumu uygulanamadı; rollback")
            raise

    def get_payment_desc_required_policy(self, conn: sqlite3.Connection) -> bool:
        v = self._read_setting(conn, "odeme_desc_required_on_key_dup")
        return (v == "1")

    def set_payment_desc_required_policy(self, conn: sqlite3.Connection, enabled: bool) -> None:
        self._write_setting(conn, "odeme_desc_required_on_key_dup", "1" if enabled else "0")
        logger.info("Payment description required policy set to %s", enabled)

    def get_yevmiye_desc_required_policy(self, conn: sqlite3.Connection) -> bool:
        v = self._read_setting(conn, "yevmiye_desc_required_on_key_dup")
        return (v == "1")

    def set_yevmiye_desc_required_policy(self, conn: sqlite3.Connection, enabled: bool) -> None:
        self._write_setting(conn, "yevmiye_desc_required_on_key_dup", "1" if enabled else "0")
        logger.info("Yevmiye description required policy set to %s", enabled)

    def get_harici_desc_required_policy(self, conn: sqlite3.Connection) -> bool:
        v = self._read_setting(conn, "harici_desc_required_on_key_dup")
        return (v == "1")

    def set_harici_desc_required_policy(self, conn: sqlite3.Connection, enabled: bool) -> None:
        self._write_setting(conn, "harici_desc_required_on_key_dup", "1" if enabled else "0")
        logger.info("Harici işler description required policy set to %s", enabled)

    def wal_checkpoint(self, conn: sqlite3.Connection, mode: str = "TRUNCATE") -> None:
        logger.debug("WAL checkpoint start; mode=%s", mode)
        conn.execute(f"PRAGMA wal_checkpoint({mode})")
        logger.info("WAL checkpoint completed with mode=%s", mode)

    def vacuum(self, conn: sqlite3.Connection) -> None:
        logger.debug("VACUUM start")
        conn.execute("VACUUM")
        logger.info("VACUUM completed")

    def apply_migrations_with_backup(self, conn: sqlite3.Connection) -> tuple[str | None, str | None]:
        logger.debug("Apply migrations with backup start")
        bpath = None
        try:
            bpath = self.backup_db(conn)
            try:
                conn.execute("PRAGMA foreign_keys = ON")
            except Exception:
                logger.warning("Enabling foreign_keys pragma failed", exc_info=True)
            apply_pending_migrations(conn)
            try:
                cur = conn.cursor()
                cur.execute("SELECT version FROM schema_version ORDER BY version DESC LIMIT 1")
                row = cur.fetchone()
                ver = row[0] if row else None
            except Exception:
                ver = None
            logger.info("DB migration completed; version=%s, backup=%s", ver, bpath)
            return ver, bpath
        except Exception:
            logger.exception("DB migration with backup failed")
            raise

    def cleanup_migration_backup_tables(self, conn: sqlite3.Connection) -> None:
        logger.debug("Cleanup migration backup tables start")
        cleanup_backup_tables(conn)
        logger.info("Migration backup tables cleaned up")

    def get_db_info(self, conn: sqlite3.Connection) -> dict:
        logger.debug("DB info requested")
        cur = conn.cursor()
        cur.execute("PRAGMA page_size"); page_size = cur.fetchone()[0]
        cur.execute("PRAGMA page_count"); page_count = cur.fetchone()[0]
        cur.execute("PRAGMA freelist_count"); freelist = cur.fetchone()[0]
        cur.execute("PRAGMA journal_mode"); journal_mode = cur.fetchone()[0]
        cur.execute("PRAGMA foreign_keys"); fk = cur.fetchone()[0]

        def count(table: str) -> int | None:
            try:
                cur.execute(f"SELECT COUNT(1) FROM {table}")
                return cur.fetchone()[0]
            except sqlite3.Error:
                return None

        c_yev = count("yevmiyeler")
        if c_yev is None:
            c_yev = count("yevmiye")
        c_ode = count("odemeler")
        try:
            fsize = os.path.getsize(DB_PATH)
        except Exception:
            fsize = None
        used_bytes = page_size * (page_count - freelist)
        info = {
            "db_path": DB_PATH,
            "file_size": fsize,
            "page_size": page_size,
            "page_count": page_count,
            "freelist": freelist,
            "used_bytes": used_bytes,
            "journal_mode": journal_mode,
            "foreign_keys": fk,
            "yevmiye_count": c_yev,
            "odeme_count": c_ode,
        }
        return info
