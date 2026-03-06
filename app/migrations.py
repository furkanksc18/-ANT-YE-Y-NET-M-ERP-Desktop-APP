import logging
import sqlite3
from datetime import datetime
import time

logger = logging.getLogger(__name__)


def _has_table(conn: sqlite3.Connection, name: str) -> bool:
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (name,))
    return cur.fetchone() is not None


def _get_columns(conn: sqlite3.Connection, table: str) -> list[str]:
    cur = conn.cursor()
    cur.execute(f"PRAGMA table_info({table})")
    return [r[1] for r in cur.fetchall()]


def ensure_schema_version_table(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_version (
            version INTEGER NOT NULL,
            applied_at TEXT NOT NULL
        )
        """
    )
    conn.commit()


def _has_any_user_tables(conn: sqlite3.Connection) -> bool:
    cur = conn.cursor()
    cur.execute(
        """
        SELECT name FROM sqlite_master
        WHERE type='table'
          AND name NOT IN ('schema_version', 'sqlite_sequence')
        LIMIT 1
        """
    )
    return cur.fetchone() is not None


def bootstrap_latest(conn: sqlite3.Connection, *, target_version: int) -> None:
    cur = conn.cursor()
    try:
        conn.execute("BEGIN")

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS calisanlar (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ad TEXT NOT NULL UNIQUE,
                unvan TEXT NOT NULL DEFAULT '',
                yevmiye_fiyati REAL NULL
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS santiyeler (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ad TEXT NOT NULL UNIQUE
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS yevmiyeler (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                "Tarih" TEXT NULL,
                calisan_id INTEGER NULL,
                santiye_id INTEGER NULL,
                "Açıklama" TEXT NULL,
                FOREIGN KEY(calisan_id) REFERENCES calisanlar(id) ON DELETE RESTRICT,
                FOREIGN KEY(santiye_id) REFERENCES santiyeler(id) ON DELETE RESTRICT
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS odemeler (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                "Tarih" TEXT NULL,
                calisan_id INTEGER NULL,
                "Ödeme Yöntemi" TEXT NULL,
                "Açıklama" TEXT NULL,
                "Tutar" REAL NULL,
                FOREIGN KEY(calisan_id) REFERENCES calisanlar(id) ON DELETE RESTRICT
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS harici_yevmiyeler (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                calisan_id INTEGER NULL,
                yevmiye_sayisi INTEGER NOT NULL,
                FOREIGN KEY(calisan_id) REFERENCES calisanlar(id) ON DELETE RESTRICT
            )
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        cur.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('unique_indexes_enabled','1')")
        cur.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('backup_policy_mode','count')")
        cur.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('backup_max_keep','50')")
        cur.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('backup_max_age_days','')")
        cur.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('unique_idx_yev','1')")
        cur.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('unique_idx_yev_with_desc','0')")
        cur.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('unique_idx_odeme','1')")
        cur.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('unique_idx_odeme_with_desc','0')")
        cur.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('unique_idx_harici','0')")
        cur.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('unique_idx_harici_with_desc','0')")
        cur.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('yevmiye_desc_required_on_key_dup','0')")
        cur.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('odeme_desc_required_on_key_dup','0')")
        cur.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('harici_desc_required_on_key_dup','0')")

        cur.execute('CREATE INDEX IF NOT EXISTS idx_yevmiyeler_tarih_santiye ON yevmiyeler("Tarih", santiye_id)')
        cur.execute('CREATE INDEX IF NOT EXISTS idx_yevmiyeler_calisan_id ON yevmiyeler(calisan_id)')
        cur.execute('CREATE INDEX IF NOT EXISTS idx_odemeler_tarih ON odemeler("Tarih")')
        cur.execute('CREATE INDEX IF NOT EXISTS idx_odemeler_calisan_id ON odemeler(calisan_id)')
        cur.execute('CREATE INDEX IF NOT EXISTS idx_odemeler_tur ON odemeler("Ödeme Yöntemi")')
        cur.execute('CREATE INDEX IF NOT EXISTS idx_harici_yevmiyeler_calisan_id ON harici_yevmiyeler(calisan_id)')

        cur.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_yevmiyeler_uniq ON yevmiyeler("Tarih", calisan_id, santiye_id)')
        cur.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_odemeler_uniq ON odemeler("Tarih", calisan_id, COALESCE("Ödeme Yöntemi",""), "Tutar")')

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS harici_isler (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                calisan_id INTEGER NULL,
                santiye_id INTEGER NULL,
                "İş Kalemi" TEXT NULL,
                "Açıklama" TEXT NULL,
                "Birim" TEXT NULL,
                "Metraj" REAL NULL,
                "Birim Fiyatı" REAL NULL,
                FOREIGN KEY(calisan_id) REFERENCES calisanlar(id) ON DELETE RESTRICT,
                FOREIGN KEY(santiye_id) REFERENCES santiyeler(id) ON DELETE RESTRICT
            )
            """
        )
        cur.execute('CREATE INDEX IF NOT EXISTS idx_harici_isler_calisan_id ON harici_isler(calisan_id)')
        cur.execute('CREATE INDEX IF NOT EXISTS idx_harici_isler_santiye_id ON harici_isler(santiye_id)')

        ensure_schema_version_table(conn)
        cur.execute(
            "INSERT INTO schema_version(version, applied_at) VALUES (?, ?)",
            (int(target_version), datetime.utcnow().isoformat()),
        )

        conn.commit()
        logger.info("DB bootstrap completed; version=%s", target_version)
    except Exception:
        logger.exception("DB bootstrap failed; rolling back")
        try:
            conn.rollback()
        except sqlite3.Error:
            pass
        raise


def migrate_v4(conn: sqlite3.Connection) -> None:
    """v4: App settings table for feature toggles and backup policy."""
    cur = conn.cursor()
    try:
        conn.execute("BEGIN")
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """
        )
        # defaults if not set
        cur.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('unique_indexes_enabled','1')")
        cur.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('backup_policy_mode','count')")
        cur.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('backup_max_keep','50')")
        cur.execute("INSERT OR IGNORE INTO app_settings(key,value) VALUES('backup_max_age_days','')")
        conn.commit()
        cur.execute(
            "INSERT INTO schema_version(version, applied_at) VALUES (?, ?)",
            (4, datetime.utcnow().isoformat()),
        )
        conn.commit()
        logger.info("DB migration v4 completed: app_settings table ready")
    except Exception:
        logger.exception("DB migration v4 failed; rolling back")
        try:
            conn.rollback()
        except sqlite3.Error:
            pass
        raise


def migrate_v6(conn: sqlite3.Connection) -> None:
    """v6: Create harici_isler table with FK to calisanlar/santiyeler and optional unique indexes.
    - Table: harici_isler(id, calisan_id, santiye_id, "İş Kalemi", "Açıklama", "Birim", "Metraj", "Birim Fiyatı")
    - Indexes: calisan_id, santiye_id
    - Optional unique index: base (calisan_id, santiye_id, COALESCE("İş Kalemi",""))
      Optional variant with desc: add COALESCE("Açıklama","")
    """
    logger.info("DB migration v6 start: create harici_isler")
    cur = conn.cursor()
    try:
        conn.execute("BEGIN")
        # ensure santiyeler table exists
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS santiyeler (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ad TEXT NOT NULL UNIQUE
            )
            """
        )
        # create table
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS harici_isler (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                calisan_id INTEGER NULL,
                santiye_id INTEGER NULL,
                "İş Kalemi" TEXT NULL,
                "Açıklama" TEXT NULL,
                "Birim" TEXT NULL,
                "Metraj" REAL NULL,
                "Birim Fiyatı" REAL NULL,
                FOREIGN KEY(calisan_id) REFERENCES calisanlar(id) ON DELETE RESTRICT,
                FOREIGN KEY(santiye_id) REFERENCES santiyeler(id) ON DELETE RESTRICT
            )
            """
        )
        # indexes
        try:
            cur.execute('CREATE INDEX IF NOT EXISTS idx_harici_isler_calisan_id ON harici_isler(calisan_id)')
            cur.execute('CREATE INDEX IF NOT EXISTS idx_harici_isler_santiye_id ON harici_isler(santiye_id)')
        except sqlite3.Error:
            pass
        # optional unique indexes based on settings
        try:
            base_on = _read_app_setting(conn, "unique_idx_harici") == "1"
            with_desc = _read_app_setting(conn, "unique_idx_harici_with_desc") == "1"
            if base_on:
                if with_desc:
                    cur.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_harici_isler_uniq_desc ON harici_isler(calisan_id, santiye_id, COALESCE("İş Kalemi",""), COALESCE("Açıklama",""))')
                else:
                    cur.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_harici_isler_uniq ON harici_isler(calisan_id, santiye_id, COALESCE("İş Kalemi",""))')
        except sqlite3.Error:
            logger.warning("Creating unique index on harici_isler failed (may be duplicates or old SQLite)", exc_info=True)

        conn.commit()
        cur.execute(
            "INSERT INTO schema_version(version, applied_at) VALUES (?, ?)",
            (6, datetime.utcnow().isoformat()),
        )
        conn.commit()
        logger.info("DB migration v6 completed successfully: harici_isler ready")
    except Exception:
        logger.exception("DB migration v6 failed; rolling back")
        try:
            conn.rollback()
        except sqlite3.Error:
            pass
        raise


def get_current_version(conn: sqlite3.Connection) -> int:
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT version FROM schema_version ORDER BY version DESC LIMIT 1"
        )
        row = cur.fetchone()
        return int(row[0]) if row else 0
    except sqlite3.Error:
        # table may not exist yet
        return 0


def _ensure_calisan_id_exists(conn: sqlite3.Connection, table: str) -> None:
    cols = _get_columns(conn, table)
    cur = conn.cursor()
    if "calisan_id" not in cols:
        cur.execute(f"ALTER TABLE {table} ADD COLUMN calisan_id INTEGER NULL")
        # Try to backfill from legacy name columns if present
        legacy_cols = set(cols)
        legacy_name = None
        if "Çalışan" in legacy_cols:
            legacy_name = "Çalışan"
        elif "Çalışan Adı" in legacy_cols:
            legacy_name = "Çalışan Adı"
        if legacy_name:
            try:
                # ensure all names exist in calisanlar, then map
                cur.execute(
                    f"INSERT OR IGNORE INTO calisanlar(ad) SELECT DISTINCT \"{legacy_name}\" FROM {table} WHERE \"{legacy_name}\" IS NOT NULL AND TRIM(\"{legacy_name}\") <> ''"
                )
                cur.execute(
                    f"UPDATE {table} SET calisan_id = (SELECT id FROM calisanlar c WHERE c.ad = {table}.\"{legacy_name}\") WHERE calisan_id IS NULL"
                )
            except sqlite3.Error:
                pass
        conn.commit()


def _validate_no_orphans(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.execute(
        """
        SELECT COUNT(*) FROM yevmiye y
        LEFT JOIN calisanlar c ON c.id = y.calisan_id
        WHERE y.calisan_id IS NOT NULL AND c.id IS NULL
        """
    )
    y_orphans = cur.fetchone()[0]
    cur.execute(
        """
        SELECT COUNT(*) FROM odemeler o
        LEFT JOIN calisanlar c ON c.id = o.calisan_id
        WHERE o.calisan_id IS NOT NULL AND c.id IS NULL
        """
    )
    o_orphans = cur.fetchone()[0]
    if y_orphans or o_orphans:
        raise RuntimeError(
            f"FK migration blocked: orphan rows -> yevmiye={y_orphans}, odemeler={o_orphans}"
        )


def _rebuild_with_fk(conn: sqlite3.Connection, table: str, create_sql: str, copy_sql: str, index_sqls: list[str]) -> None:
    cur = conn.cursor()
    # Drop temp new table if exists
    cur.execute(f"DROP TABLE IF EXISTS {table}_new")
    cur.execute(create_sql)
    cur.execute(copy_sql)
    # Rename old to unique backup name
    suffix = int(time.time())
    backup_name = f"{table}_bak_v1_{suffix}"
    cur.execute(f"ALTER TABLE {table} RENAME TO {backup_name}")
    cur.execute(f"ALTER TABLE {table}_new RENAME TO {table}")
    # Recreate indexes
    for idx_sql in index_sqls:
        cur.execute(idx_sql)


def migrate_v1(conn: sqlite3.Connection) -> None:
    logger.info("DB migration v1 start: ensure FK constraints on yevmiye/odemeler")
    conn.execute("PRAGMA foreign_keys = ON")
    ensure_schema_version_table(conn)

    # Ensure required columns exist and are backfilled
    if _has_table(conn, "yevmiye"):
        _ensure_calisan_id_exists(conn, "yevmiye")
    if _has_table(conn, "odemeler"):
        _ensure_calisan_id_exists(conn, "odemeler")

    # Validate no orphans before enabling FK
    _validate_no_orphans(conn)

    try:
        conn.execute("BEGIN")
        # yevmiye
        if _has_table(conn, "yevmiye"):
            y_create = (
                """
                CREATE TABLE yevmiye_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    "Tarih" TEXT NULL,
                    calisan_id INTEGER NULL,
                    "Şantiye" TEXT NULL,
                    "Yevmiye" REAL NULL,
                    "Açıklama" TEXT NULL,
                    FOREIGN KEY(calisan_id) REFERENCES calisanlar(id) ON DELETE RESTRICT
                )
                """
            )
            y_copy = (
                """
                INSERT INTO yevmiye_new (id, "Tarih", calisan_id, "Şantiye", "Yevmiye", "Açıklama")
                SELECT id, "Tarih", calisan_id, "Şantiye", "Yevmiye", "Açıklama" FROM yevmiye
                """
            )
            y_indexes = [
                'CREATE INDEX IF NOT EXISTS idx_yevmiye_tarih_santiye ON yevmiye("Tarih","Şantiye")',
                'CREATE INDEX IF NOT EXISTS idx_yevmiye_calisan_id ON yevmiye(calisan_id)',
            ]
            _rebuild_with_fk(conn, "yevmiye", y_create, y_copy, y_indexes)

        # odemeler
        if _has_table(conn, "odemeler"):
            o_create = (
                """
                CREATE TABLE odemeler_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    "Tarih" TEXT NULL,
                    calisan_id INTEGER NULL,
                    "Ödeme Yöntemi" TEXT NULL,
                    "Açıklama" TEXT NULL,
                    "Tutar" REAL NULL,
                    FOREIGN KEY(calisan_id) REFERENCES calisanlar(id) ON DELETE RESTRICT
                )
                """
            )
            o_copy = (
                """
                INSERT INTO odemeler_new (id, "Tarih", calisan_id, "Ödeme Yöntemi", "Açıklama", "Tutar")
                SELECT id, "Tarih", calisan_id, "Ödeme Yöntemi", "Açıklama", "Tutar" FROM odemeler
                """
            )
            o_indexes = [
                'CREATE INDEX IF NOT EXISTS idx_odemeler_tarih ON odemeler("Tarih")',
                'CREATE INDEX IF NOT EXISTS idx_odemeler_calisan_id ON odemeler(calisan_id)',
            ]
            _rebuild_with_fk(conn, "odemeler", o_create, o_copy, o_indexes)

        # set version
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO schema_version(version, applied_at) VALUES (?, ?)",
            (1, datetime.utcnow().isoformat()),
        )
        conn.commit()
        logger.info("DB migration v1 completed successfully")
    except Exception:
        logger.exception("DB migration v1 failed; rolling back")
        try:
            conn.rollback()
        except sqlite3.Error:
            pass
        raise


def migrate_v3(conn: sqlite3.Connection) -> None:
    """v3: Optional unique indexes to strengthen duplicate prevention and add useful indexes.
    - Unique index on yevmiyeler/yevmiye: ("Tarih", calisan_id, COALESCE("Şantiye",''))
    - Unique index on odemeler: ("Tarih", calisan_id, COALESCE("Ödeme Yöntemi",''), "Tutar")
    - Additional index on odemeler("Ödeme Yöntemi")
    If duplicate data exists or SQLite version lacks expression index support, creation will be skipped with a warning.
    """
    cur = conn.cursor()
    try:
        conn.execute("BEGIN")
        created: list[str] = []
        # yevmiyeler or legacy yevmiye
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='yevmiyeler'")
        ytable = 'yevmiyeler' if cur.fetchone() is not None else None
        if ytable is None:
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='yevmiye'")
            if cur.fetchone() is not None:
                ytable = 'yevmiye'
        if ytable:
            try:
                cur.execute(f'CREATE UNIQUE INDEX IF NOT EXISTS idx_{ytable}_uniq ON {ytable}("Tarih", calisan_id, COALESCE("Şantiye",""))')
                created.append(f"idx_{ytable}_uniq")
            except sqlite3.Error:
                logger.warning("Creating unique index on %s failed (duplicates may exist or SQLite too old)", ytable, exc_info=True)
        # odemeler
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='odemeler'")
        if cur.fetchone() is not None:
            try:
                cur.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_odemeler_uniq ON odemeler("Tarih", calisan_id, COALESCE("Ödeme Yöntemi",""), "Tutar")')
                created.append("idx_odemeler_uniq")
            except sqlite3.Error:
                logger.warning("Creating unique index on odemeler failed (duplicates may exist or SQLite too old)", exc_info=True)
            try:
                cur.execute('CREATE INDEX IF NOT EXISTS idx_odemeler_tur ON odemeler("Ödeme Yöntemi")')
            except sqlite3.Error:
                pass
        conn.commit()
        cur.execute(
            "INSERT INTO schema_version(version, applied_at) VALUES (?, ?)",
            (3, datetime.utcnow().isoformat()),
        )
        conn.commit()
        logger.info("DB migration v3 completed; indexes created: %s", ", ".join(created) if created else "none")
    except Exception:
        logger.exception("DB migration v3 failed; rolling back")
        try:
            conn.rollback()
        except sqlite3.Error:
            pass
        raise


def apply_pending_migrations(conn: sqlite3.Connection) -> int:
    """Apply all migrations newer than current version. Returns final version."""
    target = 6

    ensure_schema_version_table(conn)
    current = get_current_version(conn)

    if current == 0 and not _has_any_user_tables(conn):
        bootstrap_latest(conn, target_version=target)
        return target

    if current >= target:
        logger.info("No pending DB migrations (current=%s)", current)
        return current
    # Apply sequentially
    for ver in range(current + 1, target + 1):
        if ver == 1:
            migrate_v1(conn)
        elif ver == 2:
            migrate_v2(conn)
        elif ver == 3:
            migrate_v3(conn)
        elif ver == 4:
            migrate_v4(conn)
        elif ver == 5:
            migrate_v5(conn)
        elif ver == 6:
            migrate_v6(conn)
        else:
            raise RuntimeError(f"Unknown migration version: {ver}")
        logger.info("Applied DB migration v%s", ver)
    return target


def cleanup_backup_tables(conn: sqlite3.Connection) -> None:
    """Drop *_bak_* tables created during migration after verification."""
    cur = conn.cursor()
    cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND (name LIKE '%_bak_v1_%' OR name LIKE '%_bak_v2_%')"
    )
    to_drop = [r[0] for r in cur.fetchall()]
    for t in to_drop:
        logger.info("Dropping backup table: %s", t)
        cur.execute(f"DROP TABLE IF EXISTS {t}")
    # Drop legacy backup tables without version suffix (from early schema adjustments)
    for t in ("yevmiye_bak", "odemeler_bak", "calisanlar_bak"):
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (t,))
        if cur.fetchone() is not None:
            logger.info("Dropping legacy backup table: %s", t)
            cur.execute(f"DROP TABLE IF EXISTS {t}")
    conn.commit()


def _read_app_setting(conn: sqlite3.Connection, key: str) -> str | None:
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


def migrate_v5(conn: sqlite3.Connection) -> None:
    """v5: Convert yevmiye/yevmiyeler to use santiye_id FK instead of textual "Şantiye".
    - Create new table variant with santiye_id and FK
    - Backfill santiye_id from existing "Şantiye" values into santiyeler table
    - Drop old table and rename new
    - Recreate indexes on santiye_id
    - Recreate optional unique index if previously enabled (app_settings: unique_idx_yev / unique_idx_yev_with_desc)
    """
    logger.info("DB migration v5 start: yevmiye(ler) santiye_id FK conversion")
    cur = conn.cursor()
    try:
        conn.execute("BEGIN")
        # determine target table (yevmiyeler preferred, else yevmiye)
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='yevmiyeler'")
        ytable = 'yevmiyeler' if cur.fetchone() is not None else None
        if ytable is None:
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='yevmiye'")
            if cur.fetchone() is not None:
                ytable = 'yevmiye'
        if not ytable:
            logger.info("DB migration v5 skipped: no yevmiye/yevmiyeler table")
            conn.commit()
            cur.execute(
                "INSERT INTO schema_version(version, applied_at) VALUES (?, ?)",
                (5, datetime.utcnow().isoformat()),
            )
            conn.commit()
            return

        # ensure santiyeler table exists
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS santiyeler (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ad TEXT NOT NULL UNIQUE
            )
            """
        )
        # seed santiyeler from existing textual column if present
        cur.execute(f"PRAGMA table_info({ytable})")
        cols = [r[1] for r in cur.fetchall()]
        has_text_santiye = "Şantiye" in cols
        if has_text_santiye:
            try:
                cur.execute(f'SELECT DISTINCT "Şantiye" FROM {ytable} WHERE "Şantiye" IS NOT NULL AND TRIM("Şantiye") <> ""')
                vals = [r[0] for r in cur.fetchall()]
                for v in vals:
                    try:
                        cur.execute('INSERT OR IGNORE INTO santiyeler(ad) VALUES (?)', (v.strip(),))
                    except sqlite3.Error:
                        pass
            except sqlite3.Error:
                pass

        # Drop any old unique indexes referencing Şantiye
        for idx in (f"idx_{ytable}_uniq",):
            try:
                cur.execute(f"DROP INDEX IF EXISTS {idx}")
            except sqlite3.Error:
                pass

        # create new table with santiye_id
        create_sql = (
            f"""
            CREATE TABLE {ytable}_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                "Tarih" TEXT NULL,
                calisan_id INTEGER NULL,
                santiye_id INTEGER NULL,
                "Açıklama" TEXT NULL,
                FOREIGN KEY(calisan_id) REFERENCES calisanlar(id) ON DELETE RESTRICT,
                FOREIGN KEY(santiye_id) REFERENCES santiyeler(id) ON DELETE RESTRICT
            )
            """
        )
        cur.execute(create_sql)
        # copy data
        if has_text_santiye:
            copy_sql = (
                f"""
                INSERT INTO {ytable}_new (id, "Tarih", calisan_id, santiye_id, "Açıklama")
                SELECT id, "Tarih", calisan_id,
                       (SELECT id FROM santiyeler s WHERE s.ad = {ytable}."Şantiye"),
                       "Açıklama"
                FROM {ytable}
                """
            )
        else:
            # if already had santiye_id, just copy
            copy_sql = (
                f"""
                INSERT INTO {ytable}_new (id, "Tarih", calisan_id, santiye_id, "Açıklama")
                SELECT id, "Tarih", calisan_id, santiye_id, "Açıklama" FROM {ytable}
                """
            )
        cur.execute(copy_sql)

        # rename old to backup and new to original
        backup_name = f"{ytable}_bak_v5_{int(time.time())}"
        cur.execute(f"ALTER TABLE {ytable} RENAME TO {backup_name}")
        cur.execute(f"ALTER TABLE {ytable}_new RENAME TO {ytable}")

        # recreate regular indexes
        try:
            cur.execute(f'CREATE INDEX IF NOT EXISTS idx_{ytable}_tarih_santiye ON {ytable}("Tarih", santiye_id)')
        except sqlite3.Error:
            pass
        try:
            cur.execute(f'CREATE INDEX IF NOT EXISTS idx_{ytable}_calisan_id ON {ytable}(calisan_id)')
        except sqlite3.Error:
            pass

        # optionally recreate unique index according to settings
        try:
            base_on = _read_app_setting(conn, "unique_idx_yev") == "1"
            with_desc = _read_app_setting(conn, "unique_idx_yev_with_desc") == "1"
            if base_on:
                if with_desc:
                    cur.execute(f'CREATE UNIQUE INDEX IF NOT EXISTS idx_{ytable}_uniq_desc ON {ytable}("Tarih", calisan_id, santiye_id, COALESCE("Açıklama",""))')
                else:
                    cur.execute(f'CREATE UNIQUE INDEX IF NOT EXISTS idx_{ytable}_uniq ON {ytable}("Tarih", calisan_id, santiye_id)')
        except sqlite3.Error:
            logger.warning("Recreating unique index on %s failed after santiye_id migration", ytable, exc_info=True)

        conn.commit()
        cur.execute(
            "INSERT INTO schema_version(version, applied_at) VALUES (?, ?)",
            (5, datetime.utcnow().isoformat()),
        )
        conn.commit()
        logger.info("DB migration v5 completed successfully for %s", ytable)
    except Exception:
        logger.exception("DB migration v5 failed; rolling back")
        try:
            conn.rollback()
        except sqlite3.Error:
            pass
        raise

def migrate_v2(conn: sqlite3.Connection) -> None:
    """v2: Rename tables and drop deprecated columns.
    - yevmiye -> yevmiyeler, drop column "Yevmiye"
    - harici_yevmiye -> harici_yevmiyeler
    """
    logger.info("DB migration v2 start: rename yevmiye->yevmiyeler (drop Yevmiye), harici_yevmiye->harici_yevmiyeler")
    cur = conn.cursor()
    try:
        conn.execute("BEGIN")
        # yevmiye -> yevmiyeler (without "Yevmiye" column)
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='yevmiye'")
        if cur.fetchone() is not None:
            cur.execute(
                """
                CREATE TABLE yevmiyeler_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    "Tarih" TEXT NULL,
                    calisan_id INTEGER NULL,
                    "Şantiye" TEXT NULL,
                    "Açıklama" TEXT NULL,
                    FOREIGN KEY(calisan_id) REFERENCES calisanlar(id) ON DELETE RESTRICT
                )
                """
            )
            cur.execute(
                """
                INSERT INTO yevmiyeler_new (id, "Tarih", calisan_id, "Şantiye", "Açıklama")
                SELECT id, "Tarih", calisan_id, "Şantiye", "Açıklama" FROM yevmiye
                """
            )
            backup_name = f"yevmiye_bak_v2_{int(time.time())}"
            cur.execute(f"ALTER TABLE yevmiye RENAME TO {backup_name}")
            cur.execute("ALTER TABLE yevmiyeler_new RENAME TO yevmiyeler")
            # Indexes on new table
            cur.execute('CREATE INDEX IF NOT EXISTS idx_yevmiyeler_tarih_santiye ON yevmiyeler("Tarih","Şantiye")')
            cur.execute('CREATE INDEX IF NOT EXISTS idx_yevmiyeler_calisan_id ON yevmiyeler(calisan_id)')
        else:
            # If yevmiyeler exists, ensure it has no deprecated column
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='yevmiyeler'")
            if cur.fetchone() is not None:
                cur.execute("PRAGMA table_info(yevmiyeler)")
                cols = [r[1] for r in cur.fetchall()]
                if "Yevmiye" in cols:
                    cur.execute(
                        """
                        CREATE TABLE yevmiyeler_new (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            "Tarih" TEXT NULL,
                            calisan_id INTEGER NULL,
                            "Şantiye" TEXT NULL,
                            "Açıklama" TEXT NULL,
                            FOREIGN KEY(calisan_id) REFERENCES calisanlar(id) ON DELETE RESTRICT
                        )
                        """
                    )
                    cur.execute(
                        """
                        INSERT INTO yevmiyeler_new (id, "Tarih", calisan_id, "Şantiye", "Açıklama")
                        SELECT id, "Tarih", calisan_id, "Şantiye", "Açıklama" FROM yevmiyeler
                        """
                    )
                    backup_name = f"yevmiyeler_bak_v2_{int(time.time())}"
                    cur.execute(f"ALTER TABLE yevmiyeler RENAME TO {backup_name}")
                    cur.execute("ALTER TABLE yevmiyeler_new RENAME TO yevmiyeler")
                    cur.execute('CREATE INDEX IF NOT EXISTS idx_yevmiyeler_tarih_santiye ON yevmiyeler("Tarih","Şantiye")')
                    cur.execute('CREATE INDEX IF NOT EXISTS idx_yevmiyeler_calisan_id ON yevmiyeler(calisan_id)')
        # harici_yevmiye -> harici_yevmiyeler
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='harici_yevmiye'")
        if cur.fetchone() is not None:
            backup_name = f"harici_yevmiye_bak_v2_{int(time.time())}"
            cur.execute(f"ALTER TABLE harici_yevmiye RENAME TO {backup_name}")
            cur.execute(
                """
                CREATE TABLE harici_yevmiyeler (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    calisan_id INTEGER NULL,
                    yevmiye_sayisi INTEGER NOT NULL,
                    FOREIGN KEY(calisan_id) REFERENCES calisanlar(id) ON DELETE RESTRICT
                )
                """
            )
            cur.execute(
                f"INSERT INTO harici_yevmiyeler (id, calisan_id, yevmiye_sayisi) SELECT id, calisan_id, yevmiye_sayisi FROM {backup_name}"
            )
            cur.execute('CREATE INDEX IF NOT EXISTS idx_harici_yevmiyeler_calisan_id ON harici_yevmiyeler(calisan_id)')
        conn.commit()
        logger.info("DB migration v2 completed successfully")
    except Exception:
        logger.exception("DB migration v2 failed; rolling back")
        try:
            conn.rollback()
        except sqlite3.Error:
            pass
        raise
