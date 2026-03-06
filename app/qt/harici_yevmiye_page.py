from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QFormLayout,
    QLineEdit,
    QComboBox,
    QPushButton,
    QHBoxLayout,
    QMessageBox,
    QDialog,
)

from app.context import AppContext
from app.qt.add_dialogs import AddCalisanDialog
from app.ui.controllers.save_flows_controller import harici_yevmiye_kaydet_v2
from app.ui.views.harici_yevmiye_save_view import HariciYevmiyeSaveView


class HariciYevmiyePage(QWidget):
    def __init__(self, context: AppContext, parent: QWidget | None = None):
        super().__init__(parent)
        self._context = context
        self.on_refresh_kayitlar = None

        root = QVBoxLayout(self)
        root.setAlignment(Qt.AlignmentFlag.AlignTop)

        form = QFormLayout()
        root.addLayout(form)

        self.cmb_calisan = QComboBox()
        self.cmb_calisan.setEditable(False)
        calisan_row = QHBoxLayout()
        calisan_row.addWidget(self.cmb_calisan, 1)
        self.btn_add_calisan = QPushButton("Yeni Çalışan")
        self.btn_add_calisan.clicked.connect(self._add_calisan)
        calisan_row.addWidget(self.btn_add_calisan)
        form.addRow("Çalışan", calisan_row)

        self.edit_sayi = QLineEdit()
        form.addRow("Yevmiye Sayısı", self.edit_sayi)

        btn_row = QHBoxLayout()
        root.addLayout(btn_row)

        self.btn_save = QPushButton("Kaydet")
        self.btn_save.clicked.connect(lambda: self._save(clear=False))
        btn_row.addWidget(self.btn_save)

        self.btn_save_new = QPushButton("Kaydet ve Yeni")
        self.btn_save_new.clicked.connect(lambda: self._save(clear=True))
        btn_row.addWidget(self.btn_save_new)

        btn_row.addStretch(1)

        self.refresh_lookups()

    def refresh_lookups(self) -> None:
        try:
            with self._context.uow(readonly=True) as conn:
                calisanlar = self._context.calisan_service.list_names(conn)
        except Exception:
            calisanlar = []

        self.cmb_calisan.blockSignals(True)
        try:
            self.cmb_calisan.clear()
            self.cmb_calisan.addItems([str(x) for x in (calisanlar or [])])
        finally:
            self.cmb_calisan.blockSignals(False)

    def refresh_kayitlar(self) -> None:
        cb = getattr(self, "on_refresh_kayitlar", None)
        if callable(cb):
            try:
                cb()
            except Exception:
                pass
        return

    def _clear_form(self) -> None:
        self.edit_sayi.clear()

    def _toast(self, text: str) -> None:
        try:
            QMessageBox.information(self, "Bilgi", str(text))
        except Exception:
            pass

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

    def _make_view(self) -> HariciYevmiyeSaveView:
        return HariciYevmiyeSaveView(
            get_calisan=lambda: str(self.cmb_calisan.currentText() or "").strip(),
            get_sayi_txt=lambda: str(self.edit_sayi.text() or "").strip(),
            clear_form=self._clear_form,
            toast=self._toast,
            refresh_kayitlar=self.refresh_kayitlar,
            show_warning=lambda title, msg: QMessageBox.warning(self, title, msg),
            show_error=lambda title, msg: QMessageBox.critical(self, title, msg),
        )

    def _save(self, clear: bool) -> None:
        view = self._make_view()
        harici_yevmiye_kaydet_v2(self._context, view, clear=clear)
