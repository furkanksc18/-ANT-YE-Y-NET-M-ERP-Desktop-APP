from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QFormLayout,
    QLineEdit,
    QComboBox,
    QTextEdit,
    QSpinBox,
    QDialogButtonBox,
    QMessageBox,
)

from app.context import AppContext
from app.services.exceptions import DuplicateRecordError
from app.use_cases import odeme_use_cases
from app.use_cases import yevmiye_use_cases


class EditYevmiyeDialog(QDialog):
    def __init__(self, context: AppContext, rec_id: int, parent=None):
        super().__init__(parent)
        self._context = context
        self._rec_id = int(rec_id)

        self.setWindowTitle(f"Yevmiye Düzenle (Id={self._rec_id})")
        self.resize(520, 320)

        root = QVBoxLayout(self)
        form = QFormLayout()
        root.addLayout(form)

        self.edit_tarih = QLineEdit()
        form.addRow("Tarih (YYYY-MM-DD)", self.edit_tarih)

        self.cmb_calisan = QComboBox()
        self.cmb_calisan.setEditable(False)
        form.addRow("Çalışan", self.cmb_calisan)

        self.cmb_santiye = QComboBox()
        self.cmb_santiye.setEditable(False)
        form.addRow("Şantiye", self.cmb_santiye)

        self.text_aciklama = QTextEdit()
        self.text_aciklama.setFixedHeight(100)
        form.addRow("Açıklama", self.text_aciklama)

        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self._save)
        self.buttons.rejected.connect(self.reject)
        root.addWidget(self.buttons)

        self._load()

    def _load(self) -> None:
        try:
            with self._context.uow(readonly=True) as conn:
                calisanlar = self._context.calisan_service.list_names(conn)
                santiyeler = self._context.santiye_service.list_names(conn)
        except Exception:
            calisanlar = []
            santiyeler = []

        self.cmb_calisan.clear()
        self.cmb_calisan.addItems([str(x) for x in (calisanlar or [])])

        self.cmb_santiye.clear()
        self.cmb_santiye.addItem("")
        self.cmb_santiye.addItems([str(x) for x in (santiyeler or [])])

        with self._context.uow(readonly=True) as conn:
            row = self._context.yevmiye_service.get_by_id(conn, self._rec_id)
        if not row:
            QMessageBox.critical(self, "Hata", "Kayıt bulunamadı.")
            self.reject()
            return

        try:
            tarih0, calisan0, santiye0, _yev0, acik0 = row
        except Exception:
            QMessageBox.critical(self, "Hata", "Kayıt formatı beklenenden farklı.")
            self.reject()
            return

        self.edit_tarih.setText(str(tarih0 or ""))
        self._set_combo_text(self.cmb_calisan, str(calisan0 or ""))
        self._set_combo_text(self.cmb_santiye, str(santiye0 or ""))
        self.text_aciklama.setPlainText(str(acik0 or ""))

    def keyPressEvent(self, event) -> None:
        try:
            if event.key() == Qt.Key.Key_Escape:
                self.reject()
                return
        except Exception:
            pass
        super().keyPressEvent(event)

    def _set_combo_text(self, cmb: QComboBox, text: str) -> None:
        t = str(text or "")
        for i in range(cmb.count()):
            if str(cmb.itemText(i)) == t:
                cmb.setCurrentIndex(i)
                return
        if cmb.isEditable():
            cmb.setEditText(t)
        elif t:
            cmb.addItem(t)
            cmb.setCurrentIndex(cmb.count() - 1)

    def _save(self) -> None:
        tarih = str(self.edit_tarih.text() or "").strip()
        calisan = str(self.cmb_calisan.currentText() or "").strip() or None
        santiye = str(self.cmb_santiye.currentText() or "").strip() or None
        acik = str(self.text_aciklama.toPlainText() or "").strip() or None
        try:
            yevmiye_use_cases.update_yevmiye(self._context, self._rec_id, tarih, calisan, santiye, "", acik)
        except DuplicateRecordError as e:
            QMessageBox.warning(self, "Kayıt Hatası", str(e))
            return
        except ValueError as ex:
            QMessageBox.warning(self, "Uyarı", str(ex))
            return
        except Exception as ex:
            QMessageBox.critical(self, "Hata", str(ex))
            return
        self.accept()


class EditCalisanDialog(QDialog):
    def __init__(self, context: AppContext, rec_id: int, parent=None):
        super().__init__(parent)
        self._context = context
        self._rec_id = int(rec_id)

        self.setWindowTitle(f"Çalışan Düzenle (Id={self._rec_id})")
        self.resize(420, 220)

        root = QVBoxLayout(self)
        form = QFormLayout()
        root.addLayout(form)

        self.edit_ad = QLineEdit()
        form.addRow("Ad", self.edit_ad)

        self.edit_unvan = QLineEdit()
        form.addRow("Unvan", self.edit_unvan)

        self.edit_fiyat = QLineEdit()
        form.addRow("Yevmiye Fiyatı (₺)", self.edit_fiyat)

        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self._save)
        self.buttons.rejected.connect(self.reject)
        root.addWidget(self.buttons)

        self._load()

    def _load(self) -> None:
        try:
            with self._context.uow(readonly=True) as conn:
                row = self._context.calisan_service.get_by_id(conn, self._rec_id)
        except Exception as ex:
            QMessageBox.critical(self, "Hata", str(ex))
            self.reject()
            return

        if not row:
            QMessageBox.critical(self, "Hata", "Kayıt bulunamadı.")
            self.reject()
            return

        try:
            ad0, unvan0, fiyat0 = row
        except Exception:
            QMessageBox.critical(self, "Hata", "Kayıt formatı beklenenden farklı.")
            self.reject()
            return

        self.edit_ad.setText(str(ad0 or ""))
        self.edit_unvan.setText(str(unvan0 or ""))
        self.edit_fiyat.setText(str(fiyat0 if fiyat0 is not None else ""))

    def keyPressEvent(self, event) -> None:
        try:
            if event.key() == Qt.Key.Key_Escape:
                self.reject()
                return
        except Exception:
            pass
        super().keyPressEvent(event)

    def _save(self) -> None:
        ad = str(self.edit_ad.text() or "").strip()
        unvan = str(self.edit_unvan.text() or "").strip()
        fiyat_txt = str(self.edit_fiyat.text() or "").strip() or None
        try:
            with self._context.uow() as conn:
                self._context.calisan_service.guncelle(conn, self._rec_id, ad, unvan, fiyat_txt)
        except ValueError as ex:
            QMessageBox.warning(self, "Uyarı", str(ex))
            return
        except Exception as ex:
            QMessageBox.critical(self, "Hata", str(ex))
            return
        self.accept()


class EditHariciYevmiyeDialog(QDialog):
    def __init__(self, context: AppContext, rec_id: int, parent=None):
        super().__init__(parent)
        self._context = context
        self._rec_id = int(rec_id)

        self.setWindowTitle(f"Harici Yevmiye Düzenle (Id={self._rec_id})")
        self.resize(420, 220)

        root = QVBoxLayout(self)
        form = QFormLayout()
        root.addLayout(form)

        self.cmb_calisan = QComboBox()
        self.cmb_calisan.setEditable(False)
        form.addRow("Çalışan", self.cmb_calisan)

        self.spin_sayi = QSpinBox()
        self.spin_sayi.setRange(1, 10_000)
        form.addRow("Yevmiye Sayısı", self.spin_sayi)

        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self._save)
        self.buttons.rejected.connect(self.reject)
        root.addWidget(self.buttons)

        self._load()

    def _load(self) -> None:
        try:
            with self._context.uow(readonly=True) as conn:
                calisanlar = self._context.calisan_service.list_names(conn)
        except Exception:
            calisanlar = []
        self.cmb_calisan.clear()
        self.cmb_calisan.addItems([str(x) for x in (calisanlar or [])])

        with self._context.uow(readonly=True) as conn:
            row = self._context.harici_yevmiye_service.get_by_id(conn, self._rec_id)
        if not row:
            QMessageBox.critical(self, "Hata", "Kayıt bulunamadı.")
            self.reject()
            return

        try:
            calisan0, say0 = row
        except Exception:
            QMessageBox.critical(self, "Hata", "Kayıt formatı beklenenden farklı.")
            self.reject()
            return

        self._set_combo_text(self.cmb_calisan, str(calisan0 or ""))
        try:
            self.spin_sayi.setValue(int(say0 or 1))
        except Exception:
            self.spin_sayi.setValue(1)

    def keyPressEvent(self, event) -> None:
        try:
            if event.key() == Qt.Key.Key_Escape:
                self.reject()
                return
        except Exception:
            pass
        super().keyPressEvent(event)

    def _set_combo_text(self, cmb: QComboBox, text: str) -> None:
        t = str(text or "")
        for i in range(cmb.count()):
            if str(cmb.itemText(i)) == t:
                cmb.setCurrentIndex(i)
                return
        if t:
            cmb.addItem(t)
            cmb.setCurrentIndex(cmb.count() - 1)

    def _save(self) -> None:
        calisan = str(self.cmb_calisan.currentText() or "").strip() or None
        sayi = int(self.spin_sayi.value())
        try:
            with self._context.uow() as conn:
                self._context.harici_yevmiye_service.guncelle(conn, self._rec_id, calisan, sayi)
        except DuplicateRecordError as e:
            QMessageBox.warning(self, "Kayıt Hatası", str(e))
            return
        except ValueError as ex:
            QMessageBox.warning(self, "Uyarı", str(ex))
            return
        except Exception as ex:
            QMessageBox.critical(self, "Hata", str(ex))
            return
        self.accept()


class EditHariciIsDialog(QDialog):
    def __init__(self, context: AppContext, rec_id: int, parent=None):
        super().__init__(parent)
        self._context = context
        self._rec_id = int(rec_id)

        self.setWindowTitle(f"Harici İş Düzenle (Id={self._rec_id})")
        self.resize(560, 420)

        root = QVBoxLayout(self)
        form = QFormLayout()
        root.addLayout(form)

        self.cmb_calisan = QComboBox()
        self.cmb_calisan.setEditable(False)
        form.addRow("Çalışan", self.cmb_calisan)

        self.cmb_santiye = QComboBox()
        self.cmb_santiye.setEditable(False)
        form.addRow("Şantiye", self.cmb_santiye)

        self.edit_is_kalemi = QLineEdit()
        form.addRow("İş Kalemi", self.edit_is_kalemi)

        self.text_aciklama = QTextEdit()
        self.text_aciklama.setFixedHeight(80)
        form.addRow("Açıklama", self.text_aciklama)

        self.edit_birim = QLineEdit()
        form.addRow("Birim", self.edit_birim)

        self.edit_metraj = QLineEdit()
        form.addRow("Metraj", self.edit_metraj)

        self.edit_bfiyat = QLineEdit()
        form.addRow("Birim Fiyatı (₺)", self.edit_bfiyat)

        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self._save)
        self.buttons.rejected.connect(self.reject)
        root.addWidget(self.buttons)

        self._load()

    def _load(self) -> None:
        try:
            with self._context.uow(readonly=True) as conn:
                calisanlar = self._context.calisan_service.list_names(conn)
                santiyeler = self._context.santiye_service.list_names(conn)
        except Exception:
            calisanlar = []
            santiyeler = []

        self.cmb_calisan.clear()
        self.cmb_calisan.addItems([str(x) for x in (calisanlar or [])])

        self.cmb_santiye.clear()
        self.cmb_santiye.addItem("")
        self.cmb_santiye.addItems([str(x) for x in (santiyeler or [])])

        with self._context.uow(readonly=True) as conn:
            row = self._context.harici_service.get_by_id(conn, self._rec_id)
        if not row:
            QMessageBox.critical(self, "Hata", "Kayıt bulunamadı.")
            self.reject()
            return

        try:
            calisan0, santiye0, is0, acik0, bir0, metraj0, bfiyat0 = row
        except Exception:
            QMessageBox.critical(self, "Hata", "Kayıt formatı beklenenden farklı.")
            self.reject()
            return

        self._set_combo_text(self.cmb_calisan, str(calisan0 or ""))
        self._set_combo_text(self.cmb_santiye, str(santiye0 or ""))
        self.edit_is_kalemi.setText(str(is0 or ""))
        self.text_aciklama.setPlainText(str(acik0 or ""))
        self.edit_birim.setText(str(bir0 or ""))
        self.edit_metraj.setText(str(metraj0 if metraj0 is not None else ""))
        self.edit_bfiyat.setText(str(bfiyat0 if bfiyat0 is not None else ""))

    def keyPressEvent(self, event) -> None:
        try:
            if event.key() == Qt.Key.Key_Escape:
                self.reject()
                return
        except Exception:
            pass
        super().keyPressEvent(event)

    def _set_combo_text(self, cmb: QComboBox, text: str) -> None:
        t = str(text or "")
        for i in range(cmb.count()):
            if str(cmb.itemText(i)) == t:
                cmb.setCurrentIndex(i)
                return
        if t:
            cmb.addItem(t)
            cmb.setCurrentIndex(cmb.count() - 1)

    def _save(self) -> None:
        calisan = str(self.cmb_calisan.currentText() or "").strip() or None
        santiye = str(self.cmb_santiye.currentText() or "").strip() or None
        is_k = str(self.edit_is_kalemi.text() or "").strip() or None
        acik = str(self.text_aciklama.toPlainText() or "").strip() or None
        birim = str(self.edit_birim.text() or "").strip() or None
        metraj_txt = str(self.edit_metraj.text() or "").strip() or None
        bfiyat_txt = str(self.edit_bfiyat.text() or "").strip() or None
        try:
            with self._context.uow() as conn:
                self._context.harici_service.guncelle(
                    conn,
                    self._rec_id,
                    calisan,
                    santiye,
                    is_k,
                    acik,
                    birim,
                    metraj_txt,
                    bfiyat_txt,
                )
        except DuplicateRecordError as e:
            QMessageBox.warning(self, "Kayıt Hatası", str(e))
            return
        except ValueError as ex:
            QMessageBox.warning(self, "Uyarı", str(ex))
            return
        except Exception as ex:
            QMessageBox.critical(self, "Hata", str(ex))
            return
        self.accept()


class EditOdemeDialog(QDialog):
    def __init__(self, context: AppContext, rec_id: int, parent=None):
        super().__init__(parent)
        self._context = context
        self._rec_id = int(rec_id)

        self.setWindowTitle(f"Ödeme Düzenle (Id={self._rec_id})")
        self.resize(520, 340)

        root = QVBoxLayout(self)
        form = QFormLayout()
        root.addLayout(form)

        self.edit_tarih = QLineEdit()
        form.addRow("Tarih (YYYY-MM-DD)", self.edit_tarih)

        self.cmb_calisan = QComboBox()
        self.cmb_calisan.setEditable(False)
        form.addRow("Çalışan", self.cmb_calisan)

        self.cmb_tur = QComboBox()
        self.cmb_tur.setEditable(False)
        self.cmb_tur.addItems(["Nakit", "Havale", "Avans", "Prim", "Diğer"])
        form.addRow("Ödeme Yöntemi", self.cmb_tur)

        self.text_aciklama = QTextEdit()
        self.text_aciklama.setFixedHeight(90)
        form.addRow("Açıklama", self.text_aciklama)

        self.edit_tutar = QLineEdit()
        form.addRow("Tutar (₺)", self.edit_tutar)

        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self._save)
        self.buttons.rejected.connect(self.reject)
        root.addWidget(self.buttons)

        self._load()

    def _load(self) -> None:
        try:
            with self._context.uow(readonly=True) as conn:
                calisanlar = self._context.calisan_service.list_names(conn)
        except Exception:
            calisanlar = []

        self.cmb_calisan.clear()
        self.cmb_calisan.addItems([str(x) for x in (calisanlar or [])])

        with self._context.uow(readonly=True) as conn:
            row = self._context.odeme_service.get_by_id(conn, self._rec_id)
        if not row:
            QMessageBox.critical(self, "Hata", "Kayıt bulunamadı.")
            self.reject()
            return

        try:
            tarih0, calisan0, tur0, acik0, tutar0 = row
        except Exception:
            QMessageBox.critical(self, "Hata", "Kayıt formatı beklenenden farklı.")
            self.reject()
            return

        self.edit_tarih.setText(str(tarih0 or ""))
        self._set_combo_text(self.cmb_calisan, str(calisan0 or ""))
        self._set_combo_text(self.cmb_tur, str(tur0 or ""))
        self.text_aciklama.setPlainText(str(acik0 or ""))
        self.edit_tutar.setText(str(tutar0 if tutar0 is not None else ""))

    def keyPressEvent(self, event) -> None:
        try:
            if event.key() == Qt.Key.Key_Escape:
                self.reject()
                return
        except Exception:
            pass
        super().keyPressEvent(event)

    def _set_combo_text(self, cmb: QComboBox, text: str) -> None:
        t = str(text or "")
        for i in range(cmb.count()):
            if str(cmb.itemText(i)) == t:
                cmb.setCurrentIndex(i)
                return
        if t:
            cmb.addItem(t)
            cmb.setCurrentIndex(cmb.count() - 1)

    def _save(self) -> None:
        tarih = str(self.edit_tarih.text() or "").strip()
        calisan = str(self.cmb_calisan.currentText() or "").strip() or None
        tur = str(self.cmb_tur.currentText() or "").strip() or None
        acik = str(self.text_aciklama.toPlainText() or "").strip() or None
        tutar_txt = str(self.edit_tutar.text() or "").strip()
        try:
            odeme_use_cases.update_odeme(self._context, self._rec_id, tarih, calisan, tur, acik, tutar_txt)
        except DuplicateRecordError as e:
            QMessageBox.warning(self, "Kayıt Hatası", str(e))
            return
        except ValueError as ex:
            QMessageBox.warning(self, "Uyarı", str(ex))
            return
        except Exception as ex:
            QMessageBox.critical(self, "Hata", str(ex))
            return
        self.accept()
