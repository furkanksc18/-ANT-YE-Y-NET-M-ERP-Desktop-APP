from __future__ import annotations

import datetime as _dt

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QFormLayout,
    QLineEdit,
    QComboBox,
    QTextEdit,
    QListWidget,
    QPushButton,
    QHBoxLayout,
    QMessageBox,
    QDialog,
)

from app.context import AppContext
from app.qt.add_dialogs import AddCalisanDialog, AddLookupDialog
from app.qt.bulk_import_dialogs import YevmiyeBulkImportDialog
from app.ui.controllers.save_flows_controller import yevmiye_kaydet_v2
from app.ui.views.yevmiye_save_view import YevmiyeSaveView


class YevmiyePage(QWidget):
    def __init__(self, context: AppContext, parent: QWidget | None = None):
        super().__init__(parent)
        self._context = context
        self.on_refresh_kayitlar = None

        root = QVBoxLayout(self)
        root.setAlignment(Qt.AlignmentFlag.AlignTop)

        form = QFormLayout()
        root.addLayout(form)

        self.edit_tarih = QLineEdit()
        try:
            self.edit_tarih.setText(_dt.datetime.today().strftime("%Y-%m-%d"))
        except Exception:
            pass
        form.addRow("Tarih (YYYY-MM-DD)", self.edit_tarih)

        self.cmb_santiye = QComboBox()
        self.cmb_santiye.setEditable(False)
        santiye_row = QHBoxLayout()
        santiye_row.addWidget(self.cmb_santiye, 1)
        self.btn_add_santiye = QPushButton("Yeni Şantiye")
        self.btn_add_santiye.clicked.connect(self._add_santiye)
        santiye_row.addWidget(self.btn_add_santiye)
        form.addRow("Şantiye", santiye_row)

        self.cmb_calisan = QComboBox()
        self.cmb_calisan.setEditable(False)
        calisan_row = QHBoxLayout()
        calisan_row.addWidget(self.cmb_calisan, 1)
        self.btn_add_calisan = QPushButton("Yeni Çalışan")
        self.btn_add_calisan.clicked.connect(self._add_calisan)
        calisan_row.addWidget(self.btn_add_calisan)
        form.addRow("Çalışan", calisan_row)

        self.list_workers = QListWidget()
        self.list_workers.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        form.addRow("Toplu Çalışan Listesi", self.list_workers)

        workers_btn_row = QHBoxLayout()
        self.btn_add_worker = QPushButton("Listeye Ekle")
        self.btn_add_worker.clicked.connect(self._add_selected_worker)
        workers_btn_row.addWidget(self.btn_add_worker)

        self.btn_remove_worker = QPushButton("Seçileni Sil")
        self.btn_remove_worker.clicked.connect(self._remove_selected_workers)
        workers_btn_row.addWidget(self.btn_remove_worker)

        self.btn_clear_workers = QPushButton("Temizle")
        self.btn_clear_workers.clicked.connect(self._bulk_clear_workers)
        workers_btn_row.addWidget(self.btn_clear_workers)

        workers_btn_row.addStretch(1)
        root.addLayout(workers_btn_row)

        self.text_aciklama = QTextEdit()
        self.text_aciklama.setFixedHeight(90)
        form.addRow("Açıklama", self.text_aciklama)

        btn_row = QHBoxLayout()
        root.addLayout(btn_row)

        self.btn_bulk = QPushButton("Toplu İçe Aktar")
        self.btn_bulk.clicked.connect(self._open_bulk_import)
        btn_row.addWidget(self.btn_bulk)

        self.btn_save = QPushButton("Kaydet")
        self.btn_save.clicked.connect(lambda: self._save(clear=False))
        btn_row.addWidget(self.btn_save)

        self.btn_save_new = QPushButton("Kaydet ve Yeni")
        self.btn_save_new.clicked.connect(lambda: self._save(clear=True))
        btn_row.addWidget(self.btn_save_new)

        self.btn_refresh = QPushButton("Listeleri Yenile")
        self.btn_refresh.clicked.connect(self.refresh_lookups)
        btn_row.addWidget(self.btn_refresh)

        btn_row.addStretch(1)

        self.refresh_lookups()

    def _open_bulk_import(self) -> None:
        dlg = YevmiyeBulkImportDialog(
            self._context,
            refresh_lookups=self.refresh_lookups,
            refresh_kayitlar=self.refresh_kayitlar,
            parent=self,
        )
        dlg.exec()

    def refresh_lookups(self) -> None:
        try:
            with self._context.uow(readonly=True) as conn:
                calisanlar = self._context.calisan_service.list_names(conn)
                santiyeler = self._context.santiye_service.list_names(conn)
        except Exception:
            calisanlar = []
            santiyeler = []

        self.cmb_calisan.blockSignals(True)
        try:
            self.cmb_calisan.clear()
            self.cmb_calisan.addItems([str(x) for x in (calisanlar or [])])
        finally:
            self.cmb_calisan.blockSignals(False)

        self.cmb_santiye.blockSignals(True)
        try:
            self.cmb_santiye.clear()
            self.cmb_santiye.addItem("")
            self.cmb_santiye.addItems([str(x) for x in (santiyeler or [])])
        finally:
            self.cmb_santiye.blockSignals(False)

    def _set_combo_text(self, cmb: QComboBox, text: str) -> None:
        t = str(text or "")
        for i in range(cmb.count()):
            if str(cmb.itemText(i)) == t:
                cmb.setCurrentIndex(i)
                return
        if t:
            cmb.addItem(t)
            cmb.setCurrentIndex(cmb.count() - 1)

    def _add_calisan(self) -> None:
        dlg = AddCalisanDialog(self._context, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        self.refresh_lookups()
        if dlg.created_name:
            self._set_combo_text(self.cmb_calisan, dlg.created_name)

    def _add_santiye(self) -> None:
        dlg = AddLookupDialog(
            self._context,
            table="santiyeler",
            prompt="Yeni Şantiye Adı",
            on_refresh_lookups=self.refresh_lookups,
            set_value=lambda v: self._set_combo_text(self.cmb_santiye, v),
            parent=self,
        )
        dlg.exec()

    def refresh_kayitlar(self) -> None:
        cb = getattr(self, "on_refresh_kayitlar", None)
        if callable(cb):
            try:
                cb()
            except Exception:
                pass
        return

    def _add_selected_worker(self) -> None:
        name = str(self.cmb_calisan.currentText() or "").strip()
        if not name:
            QMessageBox.warning(self, "Uyarı", "Lütfen çalışan seçin.")
            return

        name_key = name.casefold()
        existing_keys = {
            str(self.list_workers.item(i).text() or "").strip().casefold() for i in range(self.list_workers.count())
        }
        if name_key in existing_keys:
            return
        self.list_workers.addItem(name)

    def _remove_selected_workers(self) -> None:
        for it in list(self.list_workers.selectedItems()):
            row = self.list_workers.row(it)
            self.list_workers.takeItem(row)

    def _bulk_clear_workers(self) -> None:
        self.list_workers.clear()

    def _get_workers(self) -> list[str]:
        items = [self.list_workers.item(i).text().strip() for i in range(self.list_workers.count())]
        items = [x for x in items if x]
        if items:
            return items
        one = str(self.cmb_calisan.currentText() or "").strip()
        return [one] if one else []

    def _clear_form(self) -> None:
        self.text_aciklama.clear()
        self._bulk_clear_workers()

    def _toast(self, text: str) -> None:
        try:
            QMessageBox.information(self, "Bilgi", str(text))
        except Exception:
            pass

    def _make_view(self) -> YevmiyeSaveView:
        return YevmiyeSaveView(
            get_tarih=lambda: str(self.edit_tarih.text() or "").strip(),
            get_santiye=lambda: str(self.cmb_santiye.currentText() or "").strip(),
            get_aciklama=lambda: str(self.text_aciklama.toPlainText() or "").strip(),
            get_workers=self._get_workers,
            clear_form=self._clear_form,
            toast=self._toast,
            refresh_lookups=self.refresh_lookups,
            refresh_kayitlar=self.refresh_kayitlar,
            ask_yes_no=lambda title, msg: QMessageBox.question(self, title, msg) == QMessageBox.StandardButton.Yes,
            show_warning=lambda title, msg: QMessageBox.warning(self, title, msg),
            show_error=lambda title, msg: QMessageBox.critical(self, title, msg),
        )

    def _save(self, clear: bool) -> None:
        view = self._make_view()
        yevmiye_kaydet_v2(self._context, view, clear=clear)
