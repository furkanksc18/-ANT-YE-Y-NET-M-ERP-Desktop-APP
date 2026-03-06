from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QFormLayout,
    QLineEdit,
    QComboBox,
    QPushButton,
    QHBoxLayout,
    QFileDialog,
    QMessageBox,
)

from app.context import AppContext
from app.db import DB_PATH
from app.services import export_rapor
from app.utils import normalize_date


class ExportExcelDialog(QDialog):
    def __init__(
        self,
        context: AppContext,
        *,
        unvan: str,
        parent=None,
    ):
        super().__init__(parent)
        self._context = context
        self._unvan = str(unvan or "Yevmiyeci")

        title = "Excel Dışa Aktar" if self._unvan == "Yevmiyeci" else "Taşeron Excel Dışa Aktar"
        self.setWindowTitle(title)
        self.resize(520, 260)

        root = QVBoxLayout(self)
        root.setAlignment(Qt.AlignmentFlag.AlignTop)

        form = QFormLayout()
        root.addLayout(form)

        self.edit_start = QLineEdit()
        self.edit_end = QLineEdit()
        form.addRow("Başlangıç", self.edit_start)
        form.addRow("Bitiş", self.edit_end)

        self.cmb_worker = QComboBox()
        self.cmb_worker.setEditable(False)
        form.addRow("Çalışan", self.cmb_worker)

        self.cmb_site = QComboBox()
        self.cmb_site.setEditable(False)
        form.addRow("Şantiye", self.cmb_site)

        btns = QHBoxLayout()
        root.addLayout(btns)

        self.btn_export = QPushButton("Dışa Aktar")
        self.btn_export.clicked.connect(self._export)
        btns.addWidget(self.btn_export)

        self.btn_cancel = QPushButton("İptal")
        self.btn_cancel.clicked.connect(self.reject)
        btns.addWidget(self.btn_cancel)

        btns.addStretch(1)

        self._load_lookups()

    def _load_lookups(self) -> None:
        try:
            with self._context.uow(readonly=True) as conn:
                calisanlar = self._context.calisan_service.list_names(conn)
                santiyeler = self._context.santiye_service.list_names(conn)
        except Exception:
            calisanlar = []
            santiyeler = []

        self.cmb_worker.clear()
        self.cmb_worker.addItem("")
        self.cmb_worker.addItems([str(x) for x in (calisanlar or [])])

        self.cmb_site.clear()
        self.cmb_site.addItem("")
        self.cmb_site.addItems([str(x) for x in (santiyeler or [])])

    def _export(self) -> None:
        start_in = str(self.edit_start.text() or "").strip()
        end_in = str(self.edit_end.text() or "").strip()
        worker_in = str(self.cmb_worker.currentText() or "").strip()
        site_in = str(self.cmb_site.currentText() or "").strip()

        start = normalize_date(start_in) if start_in else None
        end = normalize_date(end_in) if end_in else None
        worker = worker_in or None
        site = site_in or None

        default_name = "YevmiyecilerExport_filtre.xlsx" if self._unvan == "Yevmiyeci" else "TaseronExport_filtre.xlsx"
        path, _ = QFileDialog.getSaveFileName(self, "Excel Rapor Kaydet", default_name, "Excel Files (*.xlsx)")
        if not path:
            return

        try:
            export_rapor.export_excel(
                DB_PATH,
                "yevmiyeler",
                path,
                "odemeler",
                unvan=self._unvan,
                start_date=start,
                end_date=end,
                worker=worker,
                site=site,
            )
            QMessageBox.information(self, "Başarılı", f"Rapor oluşturuldu:\n{path}")
            self.accept()
        except Exception as ex:
            QMessageBox.critical(self, "Hata", str(ex))
