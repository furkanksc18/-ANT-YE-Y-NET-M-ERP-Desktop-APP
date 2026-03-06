from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from app.context import AppContext
from app.qt.bg_worker import run_in_thread
from app.qt.messagebox_utils import show_error_with_details


class UniqueIndexesDialog(QDialog):
    def __init__(self, context: AppContext, parent=None):
        super().__init__(parent)
        self._context = context
        self._supported = {"y": True, "o": True, "h": True}

        self.setWindowTitle("Opsiyonel Unique İndekslerini Ayarla")
        self.resize(820, 420)

        try:
            with self._context.uow(readonly=True) as conn:
                state = self._context.maintenance_service.get_unique_indexes_state(conn)
        except Exception:
            state = {
                "yevmiye_supported": True,
                "yevmiye_enabled": False,
                "yevmiye_include_desc": False,
                "odemeler_supported": True,
                "odemeler_enabled": False,
                "odemeler_include_desc": False,
                "harici_supported": True,
                "harici_enabled": False,
                "harici_include_desc": False,
            }

        try:
            with self._context.uow(readonly=True) as conn:
                y_req0 = bool(self._context.maintenance_service.get_yevmiye_desc_required_policy(conn))
        except Exception:
            y_req0 = False
        try:
            with self._context.uow(readonly=True) as conn:
                o_req0 = bool(self._context.maintenance_service.get_payment_desc_required_policy(conn))
        except Exception:
            o_req0 = False
        try:
            with self._context.uow(readonly=True) as conn:
                h_req0 = bool(self._context.maintenance_service.get_harici_desc_required_policy(conn))
        except Exception:
            h_req0 = False

        root = QVBoxLayout(self)
        root.setAlignment(Qt.AlignmentFlag.AlignTop)

        lbl = QLabel("Aşağıdaki opsiyonel unique indeksleri etkinleştirmek/devre dışı bırakmak için seçim yapın.")
        root.addWidget(lbl)

        self.cb_y = QCheckBox("Yevmiye(ler): (Tarih, Çalışan, Şantiye)")
        self.cb_y.setChecked(bool(state.get("yevmiye_enabled")))
        root.addWidget(self.cb_y)

        self.cb_y_desc = QCheckBox("Yevmiye (Açıklama dahil olsun)")
        self.cb_y_desc.setChecked(bool(state.get("yevmiye_include_desc")))
        self.cb_y_desc.setContentsMargins(18, 0, 0, 0)
        root.addWidget(self.cb_y_desc)

        self.cb_y_req = QCheckBox("Yevmiye'de aynı Tarih/Çalışan/Şantiye varsa Açıklama zorunlu olsun")
        self.cb_y_req.setChecked(bool(y_req0))
        self.cb_y_req.setContentsMargins(18, 0, 0, 0)
        root.addWidget(self.cb_y_req)

        self.cb_o = QCheckBox("Ödemeler: (Tarih, Çalışan, Ödeme Yöntemi, Tutar)")
        self.cb_o.setChecked(bool(state.get("odemeler_enabled")))
        root.addWidget(self.cb_o)

        self.cb_o_desc = QCheckBox("Ödemeler (Açıklama dahil olsun)")
        self.cb_o_desc.setChecked(bool(state.get("odemeler_include_desc")))
        self.cb_o_desc.setContentsMargins(18, 0, 0, 0)
        root.addWidget(self.cb_o_desc)

        self.cb_o_req = QCheckBox("Ödemelerde aynı Tarih/Çalışan/Yöntem/Tutar varsa Açıklama zorunlu olsun")
        self.cb_o_req.setChecked(bool(o_req0))
        self.cb_o_req.setContentsMargins(18, 0, 0, 0)
        root.addWidget(self.cb_o_req)

        self.cb_h = QCheckBox("Harici İşler: (Çalışan, Şantiye, İş Kalemi)")
        self.cb_h.setChecked(bool(state.get("harici_enabled")))
        root.addWidget(self.cb_h)

        self.cb_h_desc = QCheckBox("Harici İşler (Açıklama dahil olsun)")
        self.cb_h_desc.setChecked(bool(state.get("harici_include_desc")))
        self.cb_h_desc.setContentsMargins(18, 0, 0, 0)
        root.addWidget(self.cb_h_desc)

        self.cb_h_req = QCheckBox("Harici İşler'de aynı Çalışan/Şantiye/İş Kalemi varsa Açıklama zorunlu olsun")
        self.cb_h_req.setChecked(bool(h_req0))
        self.cb_h_req.setContentsMargins(18, 0, 0, 0)
        root.addWidget(self.cb_h_req)

        if not state.get("yevmiye_supported"):
            self._supported["y"] = False
            self.cb_y.setEnabled(False)
            self.cb_y_desc.setEnabled(False)
            self.cb_y_req.setEnabled(False)

        if not state.get("odemeler_supported"):
            self._supported["o"] = False
            self.cb_o.setEnabled(False)
            self.cb_o_desc.setEnabled(False)
            self.cb_o_req.setEnabled(False)

        if not state.get("harici_supported"):
            self._supported["h"] = False
            self.cb_h.setEnabled(False)
            self.cb_h_desc.setEnabled(False)
            self.cb_h_req.setEnabled(False)

        btns = QHBoxLayout()
        root.addLayout(btns)

        self.lbl_status = QLabel("")
        btns.addWidget(self.lbl_status)
        btns.addStretch(1)

        self.btn_save = QPushButton("Kaydet")
        self.btn_save.clicked.connect(self._save)
        btns.addWidget(self.btn_save)

        self.btn_cancel = QPushButton("İptal")
        self.btn_cancel.clicked.connect(self.reject)
        btns.addWidget(self.btn_cancel)

        for cb in (
            self.cb_y,
            self.cb_y_desc,
            self.cb_y_req,
            self.cb_o,
            self.cb_o_desc,
            self.cb_o_req,
            self.cb_h,
            self.cb_h_desc,
            self.cb_h_req,
        ):
            cb.stateChanged.connect(self._sync)

        self._sync()

    def _sync(self) -> None:
        y_on = self.cb_y.isChecked()
        o_on = self.cb_o.isChecked()
        h_on = self.cb_h.isChecked()

        self.cb_y_desc.setEnabled(y_on and (not self.cb_y_req.isChecked()))
        self.cb_y_req.setEnabled(y_on and (not self.cb_y_desc.isChecked()))

        self.cb_o_desc.setEnabled(o_on and (not self.cb_o_req.isChecked()))
        self.cb_o_req.setEnabled(o_on and (not self.cb_o_desc.isChecked()))

        self.cb_h_desc.setEnabled(h_on and (not self.cb_h_req.isChecked()))
        self.cb_h_req.setEnabled(h_on and (not self.cb_h_desc.isChecked()))

        if not y_on:
            self.cb_y_desc.setChecked(False)
            self.cb_y_req.setChecked(False)
        if not o_on:
            self.cb_o_desc.setChecked(False)
            self.cb_o_req.setChecked(False)
        if not h_on:
            self.cb_h_desc.setChecked(False)
            self.cb_h_req.setChecked(False)

    def _set_busy(self, busy: bool) -> None:
        if busy:
            try:
                self.lbl_status.setText("Uygulanıyor...")
            except Exception:
                pass
            for w in (
                self.cb_y,
                self.cb_y_desc,
                self.cb_y_req,
                self.cb_o,
                self.cb_o_desc,
                self.cb_o_req,
                self.cb_h,
                self.cb_h_desc,
                self.cb_h_req,
                self.btn_save,
                self.btn_cancel,
            ):
                try:
                    w.setEnabled(False)
                except Exception:
                    pass
            return

        try:
            self.lbl_status.setText("")
        except Exception:
            pass

        try:
            if self._supported.get("y", True):
                self.cb_y.setEnabled(True)
            if self._supported.get("o", True):
                self.cb_o.setEnabled(True)
            if self._supported.get("h", True):
                self.cb_h.setEnabled(True)
        except Exception:
            pass
        try:
            self.btn_save.setEnabled(True)
            self.btn_cancel.setEnabled(True)
        except Exception:
            pass
        self._sync()

    def _save(self) -> None:
        y_on = bool(self.cb_y.isChecked())
        y_desc = bool(self.cb_y_desc.isChecked())
        y_req = bool(self.cb_y_req.isChecked())

        o_on = bool(self.cb_o.isChecked())
        o_desc = bool(self.cb_o_desc.isChecked())
        o_req = bool(self.cb_o_req.isChecked())

        h_on = bool(self.cb_h.isChecked())
        h_desc = bool(self.cb_h_desc.isChecked())
        h_req = bool(self.cb_h_req.isChecked())

        if y_on:
            if QMessageBox.question(
                self,
                "Onay",
                "Yevmiye(ler) için unique indeks etkinleştirilecek. Mevcutta çakışan kayıtlar varsa işlem başarısız olabilir. Devam edilsin mi?",
            ) != QMessageBox.StandardButton.Yes:
                return

        if o_on:
            if QMessageBox.question(
                self,
                "Onay",
                "Ödemeler için unique indeks etkinleştirilecek. Mevcutta çakışan kayıtlar varsa işlem başarısız olabilir. Devam edilsin mi?",
            ) != QMessageBox.StandardButton.Yes:
                return

        if h_on:
            if QMessageBox.question(
                self,
                "Onay",
                "Harici İşler için unique indeks etkinleştirilecek. Mevcutta çakışan kayıtlar varsa işlem başarısız olabilir. Devam edilsin mi?",
            ) != QMessageBox.StandardButton.Yes:
                return

        self._set_busy(True)

        def work():
            with self._context.uow() as conn:
                self._context.maintenance_service.set_unique_indexes_state(conn, y_on, o_on, o_desc, y_desc, h_on, h_desc)
                self._context.maintenance_service.set_payment_desc_required_policy(conn, bool(o_req))
                self._context.maintenance_service.set_yevmiye_desc_required_policy(conn, bool(y_req))
                self._context.maintenance_service.set_harici_desc_required_policy(conn, bool(h_req))

        def ok(_res=None):
            self._set_busy(False)
            QMessageBox.information(self, "Bilgi", "Unique indeks/politika tercihleri güncellendi")
            self.accept()

        def err(tb: str):
            self._set_busy(False)
            show_error_with_details(self, "İşlem başarısız oldu.", tb)

        run_in_thread(work, ok, err)
