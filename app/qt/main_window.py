from __future__ import annotations

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QAction, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QLabel,
    QMenuBar,
    QHBoxLayout,
    QSizePolicy,
    QFileDialog,
    QMessageBox,
    QDialog,
    QDialogButtonBox,
    QStackedWidget,
    QPlainTextEdit,
    QPushButton,
)

from qfluentwidgets import FluentWindow, FluentIcon as FIF

from app.context import AppContext
from app.db import DB_PATH
from app.qt.appearance.settings_dialog import AppearanceSettingsDialog
from app.qt.backups_dialog import BackupsDialog
from app.qt.backup_policy_dialog import BackupPolicyDialog
from app.qt.bg_worker import run_in_thread
from app.qt.export_dialogs import ExportExcelDialog
from app.qt.maintenance_dialog import MaintenanceDialog
from app.qt.messagebox_utils import show_error_with_details
from app.qt.unique_indexes_dialog import UniqueIndexesDialog
from app.qt.harici_isler_page import HariciIslerPage
from app.qt.harici_yevmiye_page import HariciYevmiyePage
from app.qt.yevmiye_page import YevmiyePage
from app.qt.odeme_page import OdemePage
from app.qt.kayitlar_page import KayitlarPage

from app.services import export_rapor
from app.services import maintenance_workflows


class PlaceholderPage(QWidget):
    def __init__(self, title: str):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        lbl = QLabel(title)
        lbl.setObjectName("pageTitle")
        layout.addWidget(lbl)


class MainWindow(FluentWindow):
    def __init__(self, context: AppContext):
        super().__init__()
        self.context = context

        self._active_page: QWidget | None = None

        self.setWindowTitle("İlksur Kayıt")
        self.resize(1200, 780)

        self._init_pages()
        self._init_menu()
        self._init_shortcuts()

        try:
            app = QApplication.instance()
            if app is not None:
                app.installEventFilter(self)
        except Exception:
            pass

    def eventFilter(self, watched, event) -> bool:
        try:
            if event is not None and event.type() == QEvent.Type.MouseButtonPress:
                dlg = QApplication.activeModalWidget()
                if dlg is None:
                    return False

                src = watched
                try:
                    if src is not None and (src is dlg or dlg.isAncestorOf(src)):
                        return False
                except Exception:
                    # If we cannot reliably decide, do not block clicks.
                    return False

                try:
                    dlg.raise_()
                    dlg.activateWindow()
                    dlg.setFocus(Qt.FocusReason.ActiveWindowFocusReason)
                except Exception:
                    pass
                return True
        except Exception:
            return False

        return False

    def _init_shortcuts(self) -> None:
        sc_save = QShortcut(QKeySequence.Save, self)
        sc_save.setContext(Qt.ShortcutContext.ApplicationShortcut)
        sc_save.activated.connect(self._on_ctrl_s)

    def _on_ctrl_s(self) -> None:
        dlg = QApplication.activeModalWidget()
        if dlg is None:
            dlg = QApplication.activePopupWidget()

        if dlg is None:
            w = getattr(self, "_active_page", None)
            if w is self.page_yevmiye:
                try:
                    self.page_yevmiye._save(clear=False)
                except Exception:
                    pass
                return
            if w is self.page_odemeler:
                try:
                    self.page_odemeler._save(clear=False)
                except Exception:
                    pass
                return
            return

        if not isinstance(dlg, QDialog):
            dlg = dlg.window()
            if not isinstance(dlg, QDialog):
                return

        cb = getattr(dlg, "_save", None)
        if callable(cb):
            cb()
            return

        try:
            for bb in dlg.findChildren(QDialogButtonBox):
                btn = bb.button(QDialogButtonBox.StandardButton.Save)
                if btn is not None and btn.isEnabled():
                    btn.click()
                    return
        except Exception:
            return

    def _init_pages(self) -> None:
        self.page_yevmiye = YevmiyePage(context=self.context)
        self.page_yevmiye.setObjectName("page_yevmiye")
        self.page_odemeler = OdemePage(context=self.context)
        self.page_odemeler.setObjectName("page_odemeler")
        self.page_harici_yevmiye = HariciYevmiyePage(context=self.context)
        self.page_harici_yevmiye.setObjectName("page_harici_yevmiye")
        self.page_harici_isler = HariciIslerPage(context=self.context)
        self.page_harici_isler.setObjectName("page_harici_isler")
        self.page_kayitlar = KayitlarPage(context=self.context)
        self.page_kayitlar.setObjectName("page_kayitlar")

        try:
            cb = getattr(self.page_kayitlar, "refresh", None)
            if callable(cb):
                self.page_yevmiye.on_refresh_kayitlar = cb
                self.page_odemeler.on_refresh_kayitlar = cb
                self.page_harici_yevmiye.on_refresh_kayitlar = cb
                self.page_harici_isler.on_refresh_kayitlar = cb
        except Exception:
            pass

        self.addSubInterface(self.page_yevmiye, FIF.CALENDAR, "Yevmiye")
        self.addSubInterface(self.page_odemeler, FIF.MARKET, "Ödemeler")
        self.addSubInterface(self.page_harici_yevmiye, FIF.PEOPLE, "Harici Yevmiye")
        self.addSubInterface(self.page_harici_isler, FIF.DOCUMENT, "Harici İşler")
        self.addSubInterface(self.page_kayitlar, FIF.TILES, "Kayıtlar")

        self._active_page = self.page_yevmiye

        sw = getattr(self, "stackedWidget", None)
        if not isinstance(sw, QStackedWidget):
            try:
                sw = self.findChild(QStackedWidget)
            except Exception:
                sw = None
        if isinstance(sw, QStackedWidget):
            try:
                sw.currentChanged.connect(lambda _i: setattr(self, "_active_page", sw.currentWidget()))
            except Exception:
                pass

    def _init_menu(self) -> None:
        act_export_yev = QAction("Yevmiyeciler Export", self)
        act_export_yev.triggered.connect(lambda: ExportExcelDialog(self.context, unvan="Yevmiyeci", parent=self).exec())

        act_export_tas = QAction("Taşeron Export", self)
        act_export_tas.triggered.connect(lambda: ExportExcelDialog(self.context, unvan="Taşeron", parent=self).exec())

        act_appearance = QAction("Görüntü Ayarları...", self)
        act_appearance.triggered.connect(self._open_appearance_settings)

        act_backups = QAction("Yedekler...", self)
        act_backups.triggered.connect(self._open_backups)

        act_backup_policy = QAction("Yedekleme Politikası...", self)
        act_backup_policy.triggered.connect(self._open_backup_policy)

        act_maintenance = QAction("Bakım...", self)
        act_maintenance.triggered.connect(self._open_maintenance)

        act_db_info = QAction("Veritabanı Bilgisi...", self)
        act_db_info.triggered.connect(self._open_db_info)

        act_wal = QAction("WAL Sıfırla (Checkpoint TRUNCATE)", self)
        act_wal.triggered.connect(self._wal_checkpoint_truncate)

        act_vacuum = QAction("VACUUM (Yeniden Sıkıştır)", self)
        act_vacuum.triggered.connect(self._vacuum_db)

        act_migrate = QAction("Veritabanı Migrasyonu (Yedek alıp uygula)", self)
        act_migrate.triggered.connect(self._apply_db_migration_with_backup)

        act_cleanup = QAction("Yedek Tabloları Temizle (FK migrasyonları)", self)
        act_cleanup.triggered.connect(self._cleanup_backup_tables_ui)

        act_unique_indexes = QAction("Opsiyonel Unique İndeksleri...", self)
        act_unique_indexes.triggered.connect(self._open_unique_indexes)

        act_quit = QAction("Çıkış", self)
        act_quit.triggered.connect(QApplication.quit)

        mb = QMenuBar()
        mb.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        mb.setStyleSheet(
            "QMenuBar{background:transparent;}"
            "QMenuBar::item{padding:4px 10px;background:transparent;border-radius:6px;}"
            "QMenuBar::item:selected{background:rgba(0,0,0,0.06);}" 
        )
        m_file = mb.addMenu("Dosya")
        m_file.addAction(act_export_yev)
        m_file.addAction(act_export_tas)
        m_file.addSeparator()
        m_file.addAction(act_quit)

        m_maint = mb.addMenu("Bakım")
        m_maint.addAction(act_db_info)
        m_maint.addSeparator()
        m_maint.addAction(act_wal)
        m_maint.addAction(act_vacuum)
        m_maint.addSeparator()
        m_maint.addAction(act_migrate)
        m_maint.addAction(act_cleanup)

        m_settings = mb.addMenu("Ayarlar")
        m_settings.addAction(act_appearance)
        m_settings.addAction(act_backups)
        m_settings.addAction(act_backup_policy)
        m_settings.addAction(act_maintenance)
        m_settings.addAction(act_unique_indexes)

        menu_container = QWidget(self.titleBar)
        menu_container.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        lay = QHBoxLayout(menu_container)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        lay.addWidget(mb, 0, Qt.AlignmentFlag.AlignLeft)
        lay.addStretch(1)

        try:
            self.titleBar.hBoxLayout.insertWidget(1, menu_container, 1)
        except Exception:
            try:
                self.titleBar.hBoxLayout.addWidget(menu_container, 1)
            except Exception:
                pass

    def _open_appearance_settings(self) -> None:
        dlg = AppearanceSettingsDialog(self)
        dlg.exec()

    def _open_backups(self) -> None:
        dlg = BackupsDialog(self.context, self)
        dlg.exec()

    def _open_backup_policy(self) -> None:
        dlg = BackupPolicyDialog(self.context, self)
        dlg.exec()

    def _open_maintenance(self) -> None:
        dlg = MaintenanceDialog(self.context, self)
        dlg.exec()

    def _open_unique_indexes(self) -> None:
        dlg = UniqueIndexesDialog(self.context, self)
        dlg.exec()

    def _fmt_db_info(self, info: dict) -> str:
        def fmt_bytes(n: int | None) -> str:
            if n is None:
                return "?"
            try:
                n = int(n)
            except Exception:
                return "?"
            if n < 1024:
                return f"{n} B"
            if n < 1024 * 1024:
                return f"{n / 1024:.1f} KB"
            if n < 1024 * 1024 * 1024:
                return f"{n / (1024 * 1024):.2f} MB"
            return f"{n / (1024 * 1024 * 1024):.2f} GB"

        lines = [
            f"DB: {info.get('db_path')}",
            f"Dosya Boyutu: {fmt_bytes(info.get('file_size'))}",
            f"Page Size: {info.get('page_size')}",
            f"Page Count: {info.get('page_count')}",
            f"Freelist: {info.get('freelist')}",
            f"Used Bytes: {fmt_bytes(info.get('used_bytes'))}",
            f"Journal Mode: {info.get('journal_mode')}",
            f"Foreign Keys: {info.get('foreign_keys')}",
            f"Yevmiye Kayıt: {info.get('yevmiye_count')}",
            f"Ödeme Kayıt: {info.get('odeme_count')}",
        ]
        return "\n".join(lines)

    def _open_db_info(self) -> None:
        dlg = QDialog(self)
        dlg.setWindowTitle("Veritabanı Bilgisi")
        dlg.resize(820, 520)

        root = QVBoxLayout(dlg)
        txt = QPlainTextEdit()
        txt.setReadOnly(True)
        root.addWidget(txt, 1)

        btns = QHBoxLayout()
        root.addLayout(btns)
        btns.addStretch(1)

        btn_refresh = QPushButton("Yenile")
        btns.addWidget(btn_refresh)
        btn_close = QPushButton("Kapat")
        btn_close.clicked.connect(dlg.reject)
        btns.addWidget(btn_close)

        def refresh():
            try:
                with self.context.uow(readonly=True) as conn:
                    info = self.context.maintenance_service.get_db_info(conn)
            except Exception as ex:
                QMessageBox.critical(dlg, "Hata", str(ex))
                return
            try:
                txt.setPlainText(self._fmt_db_info(info))
            except Exception:
                pass

        btn_refresh.clicked.connect(refresh)
        refresh()
        dlg.exec()

    def _run_maintenance(self, *, title: str, question: str, work, ok_msg: str) -> None:
        if QMessageBox.question(self, title, question) != QMessageBox.StandardButton.Yes:
            return

        def ok(_res=None):
            QMessageBox.information(self, "Bilgi", ok_msg)

        def err(tb: str):
            show_error_with_details(self, "İşlem başarısız oldu.", tb)

        run_in_thread(work, ok, err)

    def _wal_checkpoint_truncate(self) -> None:
        def work():
            with self.context.uow() as conn:
                self.context.maintenance_service.wal_checkpoint(conn, mode="TRUNCATE")

        self._run_maintenance(
            title="Onay",
            question="WAL checkpoint çalıştırılsın mı?",
            work=work,
            ok_msg="WAL checkpoint tamamlandı",
        )

    def _vacuum_db(self) -> None:
        def work():
            with self.context.uow() as conn:
                self.context.maintenance_service.vacuum(conn)

        self._run_maintenance(
            title="Onay",
            question="VACUUM çalıştırılsın mı? Bu işlem uzun sürebilir.",
            work=work,
            ok_msg="VACUUM tamamlandı",
        )

    def _apply_db_migration_with_backup(self) -> None:
        def work():
            with self.context.uow() as conn:
                return self.context.maintenance_service.apply_migrations_with_backup(conn)

        def ok(res):
            try:
                ver, bpath = res
            except Exception:
                ver, bpath = None, None
            msg = f"Migrasyon tamamlandı. Sürüm: {ver or '?'}"
            if bpath:
                msg += f"\nYedek: {bpath}"
            QMessageBox.information(self, "Bilgi", msg)

        def err(tb: str):
            show_error_with_details(self, "İşlem başarısız oldu.", tb)

        if QMessageBox.question(self, "Onay", "Migrasyonlar yedek alınarak uygulanacak. Devam edilsin mi?") != QMessageBox.StandardButton.Yes:
            return
        run_in_thread(work, ok, err)

    def _cleanup_backup_tables_ui(self) -> None:
        def work():
            with self.context.uow() as conn:
                self.context.maintenance_service.cleanup_migration_backup_tables(conn)

        self._run_maintenance(
            title="Onay",
            question="Migrasyon yedek tabloları temizlensin mi?",
            work=work,
            ok_msg="Temizlik tamamlandı",
        )

    def _export_excel(self, *, unvan: str) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Excel Rapor Kaydet", "", "Excel Files (*.xlsx)")
        if not path:
            return
        try:
            export_rapor.export_excel(DB_PATH, "yevmiyeler", path, "odemeler", unvan=unvan)
            QMessageBox.information(self, "Başarılı", f"Rapor oluşturuldu:\n{path}")
        except Exception as ex:
            QMessageBox.critical(self, "Hata", str(ex))

    def closeEvent(self, event) -> None:
        try:
            ans = (
                QMessageBox.question(
                    self,
                    "Yedekleme",
                    "Kapatmadan önce veritabanı yedeği alınsın mı?",
                )
                == QMessageBox.StandardButton.Yes
            )
        except Exception:
            ans = False

        if ans:
            try:
                maintenance_workflows.backup_database(self.context)
                try:
                    maintenance_workflows.vacuum_database(self.context)
                except Exception:
                    pass
            except Exception as ex:
                try:
                    QMessageBox.critical(self, "Hata", str(ex))
                except Exception:
                    pass

        try:
            self.context.close()
        except Exception:
            pass
        super().closeEvent(event)
