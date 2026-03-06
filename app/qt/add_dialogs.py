from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QFormLayout,
    QLineEdit,
    QDialogButtonBox,
    QMessageBox,
)

from app.context import AppContext
from app.services.exceptions import DuplicateRecordError


class AddCalisanDialog(QDialog):
    def __init__(self, context: AppContext, parent=None):
        super().__init__(parent)
        self._context = context
        self.created_name: str | None = None

        self.setWindowTitle("Yeni Çalışan")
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
                self._context.calisan_service.ekle(conn, ad, unvan, fiyat_txt)
        except DuplicateRecordError as e:
            QMessageBox.warning(self, "Kayıt Hatası", str(e))
            return
        except ValueError as ex:
            QMessageBox.warning(self, "Uyarı", str(ex))
            return
        except Exception as ex:
            QMessageBox.critical(self, "Hata", str(ex))
            return
        self.created_name = ad
        self.accept()


class AddLookupDialog(QDialog):
    def __init__(
        self,
        context: AppContext,
        *,
        table: str,
        prompt: str,
        on_refresh_lookups=None,
        set_value=None,
        parent=None,
    ):
        super().__init__(parent)
        self._context = context
        self._table = str(table or "")
        self._on_refresh_lookups = on_refresh_lookups
        self._set_value = set_value

        self.setWindowTitle(str(prompt or "Yeni Kayıt"))
        self.resize(420, 170)

        root = QVBoxLayout(self)
        form = QFormLayout()
        root.addLayout(form)

        self.edit_val = QLineEdit()
        form.addRow(str(prompt or "Değer"), self.edit_val)

        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self._save)
        self.buttons.rejected.connect(self.reject)
        root.addWidget(self.buttons)

    def keyPressEvent(self, event) -> None:
        try:
            if event.key() == Qt.Key.Key_Escape:
                self.reject()
                return
        except Exception:
            pass
        super().keyPressEvent(event)

    def _save(self) -> None:
        val = str(self.edit_val.text() or "").strip()
        if not val:
            QMessageBox.warning(self, "Uyarı", "Boş değer eklenemez.")
            return

        try:
            if self._table == "santiyeler":
                with self._context.uow() as conn:
                    self._context.santiye_service.ekle(conn, val)
            else:
                QMessageBox.warning(self, "Uyarı", "Geçersiz lookup türü.")
                return

            try:
                cb = self._on_refresh_lookups
                if callable(cb):
                    cb()
            except Exception:
                pass

            try:
                setter = self._set_value
                if callable(setter):
                    setter(val)
            except Exception:
                pass

            self.accept()
        except DuplicateRecordError as e:
            QMessageBox.warning(self, "Kayıt Hatası", str(e))
        except ValueError as ex:
            QMessageBox.warning(self, "Uyarı", str(ex))
        except Exception as ex:
            QMessageBox.critical(self, "Hata", str(ex))


class AddSantiyeDialog(QDialog):
    def __init__(self, context: AppContext, parent=None):
        super().__init__(parent)
        self._context = context
        self.created_name: str | None = None

        self.setWindowTitle("Yeni Şantiye")
        self.resize(420, 170)

        root = QVBoxLayout(self)
        form = QFormLayout()
        root.addLayout(form)

        self.edit_ad = QLineEdit()
        form.addRow("Şantiye Adı", self.edit_ad)

        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.accepted.connect(self._save)
        self.buttons.rejected.connect(self.reject)
        root.addWidget(self.buttons)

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
        try:
            with self._context.uow() as conn:
                self._context.santiye_service.ekle(conn, ad)
        except DuplicateRecordError as e:
            QMessageBox.warning(self, "Kayıt Hatası", str(e))
            return
        except ValueError as ex:
            QMessageBox.warning(self, "Uyarı", str(ex))
            return
        except Exception as ex:
            QMessageBox.critical(self, "Hata", str(ex))
            return
        self.created_name = ad
        self.accept()
