from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QFormLayout,
    QLineEdit,
    QComboBox,
    QTextEdit,
    QPushButton,
    QHBoxLayout,
    QMessageBox,
    QDialog,
)

from app.context import AppContext
from app.qt.add_dialogs import AddCalisanDialog, AddLookupDialog
from app.ui.controllers.save_flows_controller import harici_kaydet_v2
from app.ui.views.harici_is_save_view import HariciIsSaveView


class HariciIslerPage(QWidget):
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

        self.cmb_santiye = QComboBox()
        self.cmb_santiye.setEditable(False)
        santiye_row = QHBoxLayout()
        santiye_row.addWidget(self.cmb_santiye, 1)
        self.btn_add_santiye = QPushButton("Yeni Şantiye")
        self.btn_add_santiye.clicked.connect(self._add_santiye)
        santiye_row.addWidget(self.btn_add_santiye)
        form.addRow("Şantiye", santiye_row)

        self.edit_is_kalemi = QLineEdit()
        form.addRow("İş Kalemi", self.edit_is_kalemi)

        self.text_aciklama = QTextEdit()
        self.text_aciklama.setFixedHeight(90)
        form.addRow("Açıklama", self.text_aciklama)

        self.edit_birim = QLineEdit()
        form.addRow("Birim", self.edit_birim)

        self.edit_metraj = QLineEdit()
        form.addRow("Metraj", self.edit_metraj)

        self.edit_bfiyat = QLineEdit()
        form.addRow("Birim Fiyatı (₺)", self.edit_bfiyat)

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

    def refresh_kayitlar(self) -> None:
        cb = getattr(self, "on_refresh_kayitlar", None)
        if callable(cb):
            try:
                cb()
            except Exception:
                pass
        return

    def _clear_form(self) -> None:
        self.edit_is_kalemi.clear()
        self.text_aciklama.clear()
        self.edit_birim.clear()
        self.edit_metraj.clear()
        self.edit_bfiyat.clear()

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

    def _make_view(self) -> HariciIsSaveView:
        return HariciIsSaveView(
            get_calisan=lambda: str(self.cmb_calisan.currentText() or "").strip(),
            get_santiye=lambda: str(self.cmb_santiye.currentText() or "").strip(),
            get_is_kalemi=lambda: str(self.edit_is_kalemi.text() or "").strip(),
            get_aciklama=lambda: str(self.text_aciklama.toPlainText() or "").strip(),
            get_birim=lambda: str(self.edit_birim.text() or "").strip(),
            get_metraj_txt=lambda: str(self.edit_metraj.text() or "").strip(),
            get_birim_fiyati_txt=lambda: str(self.edit_bfiyat.text() or "").strip(),
            clear_form=self._clear_form,
            toast=self._toast,
            refresh_kayitlar=self.refresh_kayitlar,
            ask_yes_no=lambda title, msg: QMessageBox.question(self, title, msg) == QMessageBox.StandardButton.Yes,
            show_warning=lambda title, msg: QMessageBox.warning(self, title, msg),
            show_error=lambda title, msg: QMessageBox.critical(self, title, msg),
        )

    def _save(self, clear: bool) -> None:
        view = self._make_view()
        harici_kaydet_v2(self._context, view, clear=clear)
