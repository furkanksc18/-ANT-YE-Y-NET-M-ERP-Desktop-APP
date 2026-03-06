from __future__ import annotations

import os
import shutil
import sqlite3
import threading
import logging
import time
from dataclasses import dataclass
from typing import Callable

from app.db import DB_PATH, ensure_schema

conn_logger = logging.getLogger("db.conn")
restore_logger = logging.getLogger("db.restore")


@dataclass(frozen=True)
class ConnectionInfo:
    conn: sqlite3.Connection
    generation: int


@dataclass(frozen=True)
class UoWInfo:
    uow_id: str
    thread_id: int
    readonly: bool
    start_time: float
    stack_snapshot: str | None


class ConnectionManager:
    def __init__(self, db_path: str | None = None, max_transaction_duration: float | None = None):
        self.db_path = db_path or DB_PATH
        self.max_transaction_duration = max_transaction_duration
        self._lock = threading.RLock()
        self._restoring = False
        self._cond = threading.Condition(self._lock)
        self._active_uow_count = 0
        self._uow_cond = threading.Condition(self._lock)
        self._generation = 0
        self._active: list[sqlite3.Connection] = []
        self._on_database_restored: list[Callable[[], None]] = []
        self._active_uow_registry: dict[str, UoWInfo] = {}

    def _uow_enter(self) -> int:
        with self._uow_cond:
            self._active_uow_count += 1
            active = int(self._active_uow_count)
        return active

    def _uow_active_count(self) -> int:
        with self._uow_cond:
            return int(self._active_uow_count)

    def _uow_register(self, uow_id: str, thread_id: int, readonly: bool, start_time: float, stack_snapshot: str | None = None) -> None:
        with self._uow_cond:
            self._active_uow_registry[uow_id] = UoWInfo(
                uow_id=uow_id,
                thread_id=int(thread_id),
                readonly=bool(readonly),
                start_time=float(start_time),
                stack_snapshot=stack_snapshot,
            )

    def _uow_unregister(self, uow_id: str) -> None:
        with self._uow_cond:
            self._active_uow_registry.pop(uow_id, None)

    def _dump_active_uows(self, now: float | None = None, include_stack: bool = False) -> None:
        try:
            t = float(now) if now is not None else time.monotonic()
        except Exception:
            t = time.monotonic()

        with self._uow_cond:
            items = list(self._active_uow_registry.values())
            active = int(self._active_uow_count)

        restore_logger.warning(
            "RESTORE_BLOCKED active=%s",
            active,
        )
        for info in items:
            dur = max(0.0, t - float(info.start_time))
            restore_logger.warning(
                "- uow_id=%s thread=%s readonly=%s duration=%ss",
                info.uow_id,
                info.thread_id,
                bool(info.readonly),
                round(dur, 6),
            )
            if include_stack and info.stack_snapshot:
                restore_logger.debug("STACK uow_id=%s\n%s", info.uow_id, info.stack_snapshot)

    def _has_long_running_uow(self, now: float | None = None) -> bool:
        if self.max_transaction_duration is None:
            return False
        try:
            t = float(now) if now is not None else time.monotonic()
        except Exception:
            t = time.monotonic()

        limit = float(self.max_transaction_duration)
        with self._uow_cond:
            for info in self._active_uow_registry.values():
                try:
                    if (t - float(info.start_time)) > limit:
                        return True
                except Exception:
                    continue
        return False

    def _uow_exit(self) -> int:
        with self._uow_cond:
            self._active_uow_count = max(0, int(self._active_uow_count) - 1)
            self._uow_cond.notify_all()
            return int(self._active_uow_count)

    @property
    def generation(self) -> int:
        with self._lock:
            return int(self._generation)

    def register_on_database_restored(self, cb: Callable[[], None]) -> None:
        with self._lock:
            self._on_database_restored.append(cb)

    def connect(self) -> ConnectionInfo:
        with self._cond:
            while self._restoring:
                self._cond.wait(timeout=0.2)
            gen = int(self._generation)

        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        conn.execute("PRAGMA foreign_keys = ON")
        fk_value = conn.execute("PRAGMA foreign_keys").fetchone()[0]
        if int(fk_value) != 1:
            try:
                conn.close()
            except Exception:
                pass
            raise RuntimeError("Foreign key enforcement could not be enabled.")

        try:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute("PRAGMA synchronous = NORMAL")
        except sqlite3.Error as ex:
            conn_logger.warning("PRAGMA set failed: %s", ex)

        try:
            ensure_schema(conn)
        except Exception:
            try:
                conn.close()
            except Exception:
                pass
            raise

        with self._lock:
            self._active.append(conn)

        return ConnectionInfo(conn=conn, generation=gen)

    def close_all(self) -> None:
        with self._lock:
            conns = list(self._active)
            self._active.clear()
        for c in conns:
            try:
                c.close()
            except Exception:
                pass

    def invalidate(self) -> None:
        with self._lock:
            self._generation += 1
        self.close_all()

    def restore_from_backup(self, backup_path: str, hard_timeout: float | None = None) -> None:
        if not os.path.isfile(backup_path):
            raise ValueError("Yedek dosyası bulunamadı")

        callbacks: list[Callable[[], None]]
        with self._cond:
            self._restoring = True
        restore_logger.info(
            "Restore started; path=%s",
            backup_path,
        )

        if self._has_long_running_uow(now=time.monotonic()):
            self._dump_active_uows(now=time.monotonic(), include_stack=restore_logger.isEnabledFor(logging.DEBUG))
            restore_logger.error(
                "Restore blocked by long-running transaction active_uow_count=%s max_transaction_duration=%s thread=%s",
                self._uow_active_count(),
                self.max_transaction_duration,
                threading.get_ident(),
            )
            with self._cond:
                self._restoring = False
                self._cond.notify_all()
            raise RuntimeError("Restore blocked by long-running transaction")

        waited_warned = False
        dumped = False
        wait_start = time.monotonic()
        try:
            with self._uow_cond:
                while int(self._active_uow_count) > 0:
                    elapsed = time.monotonic() - wait_start

                    if self._has_long_running_uow(now=time.monotonic()):
                        self._dump_active_uows(now=time.monotonic(), include_stack=restore_logger.isEnabledFor(logging.DEBUG))
                        restore_logger.error(
                            "Restore blocked by long-running transaction active_uow_count=%s max_transaction_duration=%s waited_seconds=%s thread=%s",
                            int(self._active_uow_count),
                            self.max_transaction_duration,
                            round(elapsed, 6),
                            threading.get_ident(),
                        )
                        raise RuntimeError("Restore blocked by long-running transaction")
                    if (not waited_warned) and elapsed > 3.0:
                        waited_warned = True
                        restore_logger.warning("Restore waiting >3s active_uow_count=%s", int(self._active_uow_count))

                    if (not dumped) and elapsed > 6.0:
                        dumped = True
                        self._dump_active_uows(now=time.monotonic(), include_stack=restore_logger.isEnabledFor(logging.DEBUG))

                    if (hard_timeout is not None) and elapsed > float(hard_timeout):
                        self._dump_active_uows(now=time.monotonic(), include_stack=restore_logger.isEnabledFor(logging.DEBUG))
                        restore_logger.error(
                            "Restore aborted due to active transaction timeout active_uow_count=%s waited_seconds=%s thread=%s",
                            int(self._active_uow_count),
                            round(elapsed, 6),
                            threading.get_ident(),
                        )
                        raise RuntimeError("Restore aborted due to active transaction timeout")
                    self._uow_cond.wait(timeout=0.2)
        except Exception:
            with self._cond:
                self._restoring = False
                self._cond.notify_all()
            raise

        try:
            self.close_all()

            shutil.copy2(backup_path, self.db_path)

            with self._lock:
                self._generation += 1
                callbacks = list(self._on_database_restored)

        finally:
            with self._cond:
                self._restoring = False
                self._cond.notify_all()

        restore_logger.info(
            "Restore completed; generation=%s",
            self.generation,
        )

        for cb in callbacks:
            try:
                cb()
            except Exception:
                restore_logger.exception("on_database_restored callback failed")
