from __future__ import annotations

import sqlite3
import threading
import logging
import time
import uuid
import traceback

from app.connection_manager import ConnectionManager

uow_logger = logging.getLogger("db.uow")
restore_logger = logging.getLogger("db.restore")


class UnitOfWork:
    def __init__(self, cm: ConnectionManager, readonly: bool = False):
        self._cm = cm
        self._readonly = bool(readonly)
        self._local = _thread_local
        self._entered = False
        self._conn: sqlite3.Connection | None = None
        self._owning = False
        self._id = uuid.uuid4().hex
        self._t0: float | None = None

    @property
    def conn(self) -> sqlite3.Connection:
        if self._conn is None:
            raise RuntimeError("UnitOfWork not entered")
        return self._conn

    def __enter__(self) -> sqlite3.Connection:
        if self._entered:
            return self.conn
        self._entered = True
        self._t0 = time.monotonic()

        existing = getattr(self._local, "conn", None)
        existing_depth = int(getattr(self._local, "depth", 0) or 0)
        existing_gen = getattr(self._local, "generation", None)

        if existing is not None:
            # Re-entrant: reuse current connection for nested use-cases.
            cm_gen = self._cm.generation
            if existing_gen != cm_gen:
                restore_logger.error(
                    "Generation mismatch; uow_id=%s thread=%s existing_gen=%s cm_gen=%s",
                    self._id,
                    threading.get_ident(),
                    existing_gen,
                    cm_gen,
                )
                raise RuntimeError("Stale DB connection detected after restore")
            self._conn = existing
            self._owning = False
            self._local.depth = existing_depth + 1

            active = -1
            try:
                active = self._cm._uow_active_count()
            except Exception:
                pass

            uow_logger.debug(
                "UOW_ENTER id=%s thread=%s owning=%s readonly=%s active=%s",
                self._id,
                threading.get_ident(),
                False,
                self._readonly,
                active,
            )
            return self._conn

        info = self._cm.connect()
        self._conn = info.conn
        self._owning = True
        self._local.conn = self._conn
        self._local.generation = info.generation
        self._local.depth = 1

        active = self._cm._uow_enter()
        try:
            stack: str | None = None
            if uow_logger.isEnabledFor(logging.DEBUG):
                try:
                    stack = "".join(traceback.format_stack())
                except Exception:
                    stack = None

            try:
                self._cm._uow_register(
                    uow_id=self._id,
                    thread_id=threading.get_ident(),
                    readonly=self._readonly,
                    start_time=float(self._t0 or time.monotonic()),
                    stack_snapshot=stack,
                )
            except Exception:
                # Registry should never break UoW semantics.
                pass

            uow_logger.debug(
                "UOW_ENTER id=%s thread=%s owning=%s readonly=%s active=%s",
                self._id,
                threading.get_ident(),
                True,
                self._readonly,
                active,
            )

            if self._readonly:
                try:
                    self._conn.execute("PRAGMA query_only = ON")
                except Exception:
                    uow_logger.error(
                        "UOW_ENTER_FAIL id=%s reason=%s thread=%s",
                        self._id,
                        "query_only_on_failed",
                        threading.get_ident(),
                    )
                    raise

            if not self._readonly:
                try:
                    self._conn.execute("BEGIN")
                except Exception:
                    uow_logger.error(
                        "UOW_ENTER_FAIL id=%s reason=%s thread=%s",
                        self._id,
                        "begin_failed",
                        threading.get_ident(),
                    )
                    raise

            return self._conn
        except Exception:
            # Leak-proof: if anything fails after _uow_enter(), ensure decrement + cleanup.
            try:
                self._cm._uow_unregister(self._id)
            except Exception:
                pass
            try:
                self._cm._uow_exit()
            except Exception:
                pass
            try:
                if self._conn is not None:
                    self._conn.close()
            except Exception:
                pass
            try:
                self._local.conn = None
                self._local.generation = None
                self._local.depth = 0
            except Exception:
                pass
            self._conn = None
            self._entered = False
            self._owning = False
            raise

    def __exit__(self, exc_type, exc, tb) -> None:
        if not self._entered:
            return

        commit_ok = False
        active_after: int | None = None
        duration = None
        try:
            if self._t0 is not None:
                duration = time.monotonic() - self._t0
        except Exception:
            duration = None

        try:
            if not self._owning:
                # nested
                try:
                    depth = int(getattr(self._local, "depth", 1) or 1)
                    self._local.depth = max(1, depth - 1)
                except Exception:
                    pass
                return

            # owning scope
            if self._readonly:
                try:
                    self.conn.execute("PRAGMA query_only = OFF")
                except Exception:
                    uow_logger.exception(
                        "Failed to disable query_only; uow_id=%s thread=%s",
                        self._id,
                        threading.get_ident(),
                    )
                    raise
                return

            if exc_type is None:
                try:
                    self.conn.commit()
                    commit_ok = True
                except Exception:
                    uow_logger.exception("Commit failed; uow_id=%s thread=%s", self._id, threading.get_ident())
                    try:
                        self.conn.rollback()
                    except Exception:
                        pass
                    raise
            else:
                try:
                    self.conn.rollback()
                except Exception:
                    uow_logger.exception("Rollback failed; uow_id=%s thread=%s", self._id, threading.get_ident())
        finally:
            if self._owning:
                try:
                    self._cm._uow_unregister(self._id)
                except Exception:
                    pass
                active_after = self._cm._uow_exit()
                try:
                    self.conn.close()
                except Exception:
                    pass

                try:
                    self._local.conn = None
                    self._local.generation = None
                    self._local.depth = 0
                except Exception:
                    pass

            self._conn = None
            self._entered = False
            self._owning = False

            if duration is not None and duration > 1.0:
                uow_logger.warning("UOW_SLOW id=%s duration=%s", self._id, round(duration, 6))

            uow_logger.debug(
                "UOW_EXIT id=%s duration=%s commit=%s active=%s",
                self._id,
                None if duration is None else round(duration, 6),
                bool(commit_ok),
                -1 if active_after is None else int(active_after),
            )


_thread_local = threading.local()
