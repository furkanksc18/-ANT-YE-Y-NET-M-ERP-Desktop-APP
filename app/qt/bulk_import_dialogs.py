from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QLabel,
    QTextEdit,
    QPushButton,
    QHBoxLayout,
    QFileDialog,
    QMessageBox,
)

from app.context import AppContext
from app.qt.bg_worker import run_in_thread
from app.qt.messagebox_utils import show_error_with_details
from app.ui.controllers import odeme_bulk_import, yevmiye_bulk_import
from app.ui.controllers.odeme_bulk_import import start_import_v2 as start_odeme_import_v2
from app.ui.controllers.yevmiye_bulk_import import start_import_v2 as start_yevmiye_import_v2
from app.ui.views.bulk_import_view import BulkImportView


class _BulkImportDialog(QDialog):
    def __init__(
        self,
        context: AppContext,
        *,
        title: str,
        hint: str,
        sample_line: str,
        read_csv: Callable[[str], str],
        start_import: Callable[[AppContext, BulkImportView, str], None],
        refresh_lookups: Callable[[], None] | None,
        refresh_kayitlar: Callable[[], None] | None,
        parent=None,
    ):
        super().__init__(parent)
        self._context = context
        self._hint = str(hint or "")
        self._sample_line = str(sample_line or "")
        self._read_csv = read_csv
        self._start_import = start_import
        self._refresh_lookups = refresh_lookups
        self._refresh_kayitlar = refresh_kayitlar

        self.setWindowTitle(str(title or "Toplu Yapıştır / CSV İçe Aktar"))
        self.resize(880, 520)

        root = QVBoxLayout(self)
        root.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.lbl_hint = QLabel(self._hint)
        root.addWidget(self.lbl_hint)

        self.txt = QTextEdit()
        self.txt.setMinimumHeight(320)
        root.addWidget(self.txt, 1)

        btns = QHBoxLayout()
        root.addLayout(btns)

        self.btn_open_csv = QPushButton("CSV Dosyası Aç")
        self.btn_open_csv.clicked.connect(self._open_csv)
        btns.addWidget(self.btn_open_csv)

        self.btn_sample = QPushButton("Örnek Satır Ekle")
        self.btn_sample.clicked.connect(self._insert_sample)
        btns.addWidget(self.btn_sample)

        self.btn_import = QPushButton("İçe Aktar")
        self.btn_import.clicked.connect(self._do_import)
        btns.addWidget(self.btn_import)

        btns.addStretch(1)

        self.btn_close = QPushButton("Kapat")
        self.btn_close.clicked.connect(self.reject)
        btns.addWidget(self.btn_close)

    def keyPressEvent(self, event) -> None:
        try:
            if event.key() == Qt.Key.Key_Escape:
                self.reject()
                return
        except Exception:
            pass
        super().keyPressEvent(event)

    def _set_busy(self, busy: bool) -> None:
        for w in (self.btn_open_csv, self.btn_sample, self.btn_import, self.btn_close, self.txt):
            try:
                w.setEnabled(not busy)
            except Exception:
                pass

    def _toast_in(self, parent, msg: str) -> None:
        try:
            QMessageBox.information(parent, "Bilgi", str(msg))
        except Exception:
            pass

    def _open_csv(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "CSV seç", "", "CSV Files (*.csv);;All Files (*)")
        if not path:
            return
        try:
            data = self._read_csv(path)
            self.txt.clear()
            self.txt.setPlainText(str(data or ""))
        except Exception as ex:
            QMessageBox.critical(self, "Hata", str(ex))

    def _insert_sample(self) -> None:
        try:
            cur = self.txt.toPlainText() or ""
        except Exception:
            cur = ""
        if cur and (not cur.endswith("\n")):
            cur += "\n"
        cur += self._sample_line
        self.txt.setPlainText(cur)

    def _run_bg(self, work, on_success):
        def ok(res):
            self._set_busy(False)
            try:
                on_success(res)
            except Exception:
                pass

        def err(tb: str):
            self._set_busy(False)
            show_error_with_details(self, "İşlem başarısız oldu.", tb)

        run_in_thread(work, ok, err)

    def _make_view(self) -> BulkImportView:
        return BulkImportView(
            run_bg=lambda work, ok: self._run_bg(work, ok),
            refresh_lookups=lambda: self._refresh_lookups() if callable(self._refresh_lookups) else None,
            refresh_kayitlar=lambda: self._refresh_kayitlar() if callable(self._refresh_kayitlar) else None,
            toast=lambda msg: self._toast_in(self, msg),
            toast_in=lambda parent, msg: self._toast_in(parent, msg),
        )

    def _do_import(self) -> None:
        data = str(self.txt.toPlainText() or "")
        view = self._make_view()

        self._set_busy(True)

        try:
            self._start_import(self._context, view, data, parent=self)
        except ValueError as ex:
            self._set_busy(False)
            QMessageBox.warning(self, "Uyarı", str(ex))
        except Exception as ex:
            self._set_busy(False)
            QMessageBox.critical(self, "Hata", str(ex))


class YevmiyeBulkImportDialog(_BulkImportDialog):
    def __init__(
        self,
        context: AppContext,
        *,
        refresh_lookups: Callable[[], None] | None,
        refresh_kayitlar: Callable[[], None] | None,
        parent=None,
    ):
        super().__init__(
            context,
            title="Toplu Yapıştır / CSV İçe Aktar",
            hint="Sütun sırası: Tarih, Çalışan, Şantiye, Açıklama",
            sample_line="18.12.2025,Ali Yılmaz,Merkez,Günlük yevmiye\n",
            read_csv=yevmiye_bulk_import.read_csv_as_lines,
            start_import=start_yevmiye_import_v2,
            refresh_lookups=refresh_lookups,
            refresh_kayitlar=refresh_kayitlar,
            parent=parent,
        )


class OdemeBulkImportDialog(_BulkImportDialog):
    def __init__(
        self,
        context: AppContext,
        *,
        refresh_lookups: Callable[[], None] | None,
        refresh_kayitlar: Callable[[], None] | None,
        parent=None,
    ):
        super().__init__(
            context,
            title="Ödemeler - Toplu Yapıştır / CSV İçe Aktar",
            hint="Sütun sırası: Çalışan, Tarih, Ödeme Yöntemi, Açıklama, Tutar",
            sample_line="Ali Yılmaz,18.12.2025,Nakit,Avans,1500\n",
            read_csv=odeme_bulk_import.read_csv_as_lines,
            start_import=start_odeme_import_v2,
            refresh_lookups=refresh_lookups,
            refresh_kayitlar=refresh_kayitlar,
            parent=parent,
        )
