from __future__ import annotations

import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QVBoxLayout,
    QTableWidget,
    QTableWidgetItem,
    QPushButton,
    QLabel,
    QMessageBox,
)

from app.context import AppContext
from app.qt.bg_worker import run_in_thread
from app.qt.messagebox_utils import show_error_with_details
from app.services import maintenance_workflows


class BackupsDialog(QDialog):
    def __init__(self, context: AppContext, parent=None):
        super().__init__(parent)
        self._context = context

        self.setWindowTitle("Yedekler")
        self.resize(860, 480)

        root = QVBoxLayout(self)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Ad", "Tarih", "Boyut (MB)", "Yol"])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        root.addWidget(self.table, 1)

        btns = QHBoxLayout()
        root.addLayout(btns)

        self.lbl_status = QLabel("")
        btns.addWidget(self.lbl_status)

        self.btn_refresh = QPushButton("Yenile")
        self.btn_refresh.clicked.connect(self.refresh)
        btns.addWidget(self.btn_refresh)

        self.btn_backup_now = QPushButton("Şimdi Yedek Al")
        self.btn_backup_now.clicked.connect(self.backup_now)
        btns.addWidget(self.btn_backup_now)

        self.btn_restore = QPushButton("Geri Yükle")
        self.btn_restore.clicked.connect(self.restore_selected)
        btns.addWidget(self.btn_restore)

        self.btn_delete = QPushButton("Sil")
        self.btn_delete.clicked.connect(self.delete_selected)
        btns.addWidget(self.btn_delete)

        btns.addStretch(1)

        self.btn_close = QPushButton("Kapat")
        self.btn_close.clicked.connect(self.reject)
        btns.addWidget(self.btn_close)

        self.refresh()

    def _set_busy(self, busy: bool) -> None:
        try:
            self.lbl_status.setText("Uygulanıyor..." if busy else "")
        except Exception:
            pass
        for w in (self.btn_refresh, self.btn_backup_now, self.btn_restore, self.btn_delete, self.btn_close):
            try:
                w.setEnabled(not busy)
            except Exception:
                pass

    def _selected_path(self) -> str | None:
        try:
            rows = self.table.selectionModel().selectedRows()
        except Exception:
            rows = []
        if not rows:
            return None
        r = rows[0].row()
        it = self.table.item(r, 3)
        if it is None:
            return None
        p = str(it.text() or "").strip()
        return p or None

    def refresh(self) -> None:
        self._set_busy(True)

        def work():
            return list(self._context.maintenance_service.list_backups())

        def ok(items):
            self.table.setRowCount(0)
            for it in (items or []):
                name = str(it.get("name") or "")
                dt = str(it.get("datetime") or "")
                path = str(it.get("path") or "")
                try:
                    size_mb = float(it.get("size") or 0) / (1024 * 1024)
                    size_txt = f"{size_mb:.2f}"
                except Exception:
                    size_txt = "?"

                r = self.table.rowCount()
                self.table.insertRow(r)
                for c, v in enumerate((name, dt, size_txt, path)):
                    cell = QTableWidgetItem(str(v))
                    if c == 2:
                        cell.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                    self.table.setItem(r, c, cell)

            try:
                self.table.resizeColumnsToContents()
            except Exception:
                pass
            self._set_busy(False)

        def err(tb: str):
            self._set_busy(False)
            show_error_with_details(self, "İşlem başarısız oldu.", tb)

        run_in_thread(work, ok, err)

    def backup_now(self) -> None:
        self._set_busy(True)

        def work():
            with self._context.uow() as conn:
                self._context.maintenance_service.backup_db(conn)

        def ok(_res=None):
            self._set_busy(False)
            self.refresh()
            QMessageBox.information(self, "Bilgi", "Yedek alındı.")

        def err(tb: str):
            self._set_busy(False)
            show_error_with_details(self, "İşlem başarısız oldu.", tb)

        run_in_thread(work, ok, err)

    def restore_selected(self) -> None:
        p = self._selected_path()
        if not p:
            QMessageBox.warning(self, "Uyarı", "Lütfen bir yedek seçin")
            return
        if QMessageBox.question(self, "Onay", "Seçili yedek geri yüklenecek. Devam edilsin mi?") != QMessageBox.StandardButton.Yes:
            return

        backup_before = False
        try:
            backup_before = (
                QMessageBox.question(
                    self,
                    "Yedekleme",
                    "Geri yüklemeden önce mevcut veritabanının bir yedeği alınsın mı?",
                )
                == QMessageBox.StandardButton.Yes
            )
        except Exception:
            backup_before = False

        self._set_busy(True)

        def work():
            maintenance_workflows.restore_backup(self._context, p, backup_before=bool(backup_before))

        def ok(_res=None):
            self._set_busy(False)
            QMessageBox.information(self, "Bilgi", "Yedek geri yüklendi")
            self.refresh()

        def err(tb: str):
            self._set_busy(False)
            show_error_with_details(self, "İşlem başarısız oldu.", tb)

        run_in_thread(work, ok, err)

    def delete_selected(self) -> None:
        p = self._selected_path()
        if not p:
            QMessageBox.warning(self, "Uyarı", "Lütfen bir yedek seçin")
            return
        if QMessageBox.question(self, "Onay", "Seçili yedek silinsin mi?") != QMessageBox.StandardButton.Yes:
            return
        self._set_busy(True)

        def work():
            os.remove(p)

        def ok(_res=None):
            self._set_busy(False)
            self.refresh()

        def err(tb: str):
            self._set_busy(False)
            show_error_with_details(self, "İşlem başarısız oldu.", tb)

        run_in_thread(work, ok, err)
