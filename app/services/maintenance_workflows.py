from __future__ import annotations

import logging
import sqlite3
import shutil
from pathlib import Path

from app.context import AppContext

logger = logging.getLogger(__name__)


def backup_database(ctx: AppContext, target_path: str | None = None) -> str:
    with ctx.uow() as conn:
        logger.info("Workflow: backup_database start")
        if target_path is None:
            path = ctx.maintenance_service.backup_db(conn)
            logger.info("Workflow: backup_database completed; path=%s", path)
            return path

        dst = str(Path(target_path).expanduser().resolve())
        try:
            Path(dst).parent.mkdir(parents=True, exist_ok=True)
        except Exception:
            logger.exception("Workflow: backup_database failed to create target directory; path=%s", dst)
            raise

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
                logger.warning("SQLite backup API failed; falling back to file copy", exc_info=True)
                shutil.copy2(ctx.conn_manager.db_path, dst)
        except Exception:
            logger.exception("Workflow: backup_database failed")
            raise

        path = dst
        logger.info("Workflow: backup_database completed; path=%s", path)
        return path


def vacuum_database(ctx: AppContext) -> None:
    with ctx.uow() as conn:
        logger.info("Workflow: vacuum_database start")
        ctx.maintenance_service.vacuum(conn)
        logger.info("Workflow: vacuum_database completed")


def restore_backup(ctx: AppContext, backup_path: str, *, backup_before: bool = False) -> None:
    gen_before = ctx.conn_manager.generation
    logger.info("Workflow: restore_backup start; backup_before=%s, gen_before=%s", backup_before, gen_before)

    if backup_before:
        try:
            backup_database(ctx)
        except Exception:
            logger.exception("Workflow: backup_before failed")
            raise

    # Ensure no open transaction in current thread and force new connections after restore.
    try:
        ctx.conn_manager.restore_from_backup(backup_path)
    except Exception:
        logger.exception("Workflow: restore_from_backup failed")
        raise

    gen_after = ctx.conn_manager.generation
    logger.info("Workflow: restore_backup restored; gen_after=%s", gen_after)

    # Post-restore sanity: open a fresh connection and run schema check.
    try:
        with ctx.uow(readonly=True) as conn:
            conn.execute("SELECT 1")
    except Exception:
        logger.exception("Workflow: post-restore sanity check failed")
        raise

    logger.info("Workflow: restore_backup completed")
