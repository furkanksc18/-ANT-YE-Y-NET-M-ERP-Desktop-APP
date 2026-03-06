from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QGroupBox,
    QFormLayout,
    QCheckBox,
    QSpinBox,
    QRadioButton,
    QPushButton,
    QMessageBox,
)

from app.context import AppContext


class BackupPolicyDialog(QDialog):
    def __init__(self, context: AppContext, parent=None):
        super().__init__(parent)
        self._context = context

        self.setWindowTitle("Yedekleme Politikası")
        self.resize(520, 260)

        with self._context.uow(readonly=True) as conn:
            pol = self._context.maintenance_service.get_backup_policy(conn)

        root = QVBoxLayout(self)
        root.setAlignment(Qt.AlignmentFlag.AlignTop)

        keep_row = QHBoxLayout()
        root.addLayout(keep_row)
        self.chk_keep = QCheckBox("Maksimum Yedek Sayısı")
        keep_row.addWidget(self.chk_keep)
        self.spin_keep = QSpinBox()
        self.spin_keep.setRange(0, 9999)
        keep_row.addWidget(self.spin_keep)
        keep_row.addStretch(1)

        age_row = QHBoxLayout()
        root.addLayout(age_row)
        self.chk_age = QCheckBox("Maksimum Yaş (Gün)")
        age_row.addWidget(self.chk_age)
        self.spin_age = QSpinBox()
        self.spin_age.setRange(0, 36500)
        age_row.addWidget(self.spin_age)
        age_row.addStretch(1)

        grp = QGroupBox("Kombinasyon")
        root.addWidget(grp)
        grp_lay = QFormLayout(grp)

        self.rad_and = QRadioButton("ve")
        self.rad_or = QRadioButton("veya")
        grp_lay.addRow(self.rad_and, self.rad_or)

        btns = QHBoxLayout()
        root.addLayout(btns)
        btns.addStretch(1)
        self.btn_save = QPushButton("Kaydet")
        self.btn_save.clicked.connect(self._save)
        btns.addWidget(self.btn_save)
        self.btn_cancel = QPushButton("İptal")
        self.btn_cancel.clicked.connect(self.reject)
        btns.addWidget(self.btn_cancel)

        mode = str(pol.get("mode") or "off")
        max_keep = pol.get("max_keep")
        max_age = pol.get("max_age_days")

        keep_on = (mode in ("count", "and", "or")) and (max_keep is not None)
        age_on = (mode in ("age", "and", "or")) and (max_age is not None)

        self.chk_keep.setChecked(bool(keep_on))
        self.chk_age.setChecked(bool(age_on))

        self.spin_keep.setValue(int(max_keep if max_keep is not None else 50))
        self.spin_age.setValue(int(max_age if max_age is not None else 365))

        if mode == "or":
            self.rad_or.setChecked(True)
        else:
            self.rad_and.setChecked(True)

        self.chk_keep.stateChanged.connect(self._sync_state)
        self.chk_age.stateChanged.connect(self._sync_state)
        self._sync_state()

    def _sync_state(self) -> None:
        keep_on = self.chk_keep.isChecked()
        age_on = self.chk_age.isChecked()
        both = keep_on and age_on

        self.spin_keep.setEnabled(keep_on)
        self.spin_age.setEnabled(age_on)

        self.rad_and.setEnabled(both)
        self.rad_or.setEnabled(both)

    def _save(self) -> None:
        try:
            keep_on = self.chk_keep.isChecked()
            age_on = self.chk_age.isChecked()

            if not keep_on and not age_on:
                mode = "off"
                max_keep = None
                max_age = None
            elif keep_on and not age_on:
                mode = "count"
                max_keep = int(self.spin_keep.value())
                max_age = None
            elif age_on and not keep_on:
                mode = "age"
                max_keep = None
                max_age = int(self.spin_age.value())
            else:
                mode = "or" if self.rad_or.isChecked() else "and"
                max_keep = int(self.spin_keep.value())
                max_age = int(self.spin_age.value())

            if max_keep is not None and max_keep < 0:
                raise ValueError("Maksimum yedek sayısı 0 veya daha büyük olmalı")
            if max_age is not None and max_age < 0:
                raise ValueError("Maksimum yaş (gün) 0 veya daha büyük olmalı")

            with self._context.uow() as conn:
                self._context.maintenance_service.set_backup_policy(conn, mode, max_keep, max_age)
            QMessageBox.information(self, "Bilgi", "Yedekleme politikası güncellendi")
            self.accept()
        except Exception as ex:
            QMessageBox.warning(self, "Uyarı", str(ex))
