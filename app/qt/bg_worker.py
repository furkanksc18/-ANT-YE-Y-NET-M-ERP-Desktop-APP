from __future__ import annotations

import traceback
from typing import Any, Callable

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot


class WorkerSignals(QObject):
    finished = Signal(object)
    error = Signal(str)


class Worker(QRunnable):
    def __init__(self, fn: Callable[[], Any]):
        super().__init__()
        self.fn = fn
        self.signals = WorkerSignals()

    @Slot()
    def run(self) -> None:
        try:
            res = self.fn()
        except Exception:
            self.signals.error.emit(traceback.format_exc())
            return
        self.signals.finished.emit(res)


def run_in_thread(fn: Callable[[], Any], on_finished: Callable[[Any], None], on_error: Callable[[str], None]) -> None:
    w = Worker(fn)
    w.signals.finished.connect(on_finished)
    w.signals.error.connect(on_error)
    QThreadPool.globalInstance().start(w)
