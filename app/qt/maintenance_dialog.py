from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QGroupBox,
    QPushButton,
    QLabel,
    QPlainTextEdit,
    QMessageBox,
)

from app.context import AppContext
from app.qt.bg_worker import run_in_thread
from app.qt.messagebox_utils import show_error_with_details


class MaintenanceDialog(QDialog):
    def __init__(self, context: AppContext, parent=None):
        super().__init__(parent)
        self._context = context

        self.setWindowTitle("Bakım")
        self.resize(820, 520)

        root = QVBoxLayout(self)
        root.setAlignment(Qt.AlignmentFlag.AlignTop)

        grp_info = QGroupBox("Veritabanı Bilgisi")
        root.addWidget(grp_info)
        info_lay = QVBoxLayout(grp_info)

        self.txt_info = QPlainTextEdit()
        self.txt_info.setReadOnly(True)
        self.txt_info.setMinimumHeight(180)
        info_lay.addWidget(self.txt_info)

        info_btns = QHBoxLayout()
        info_lay.addLayout(info_btns)
        self.btn_refresh_info = QPushButton("Bilgiyi Yenile")
        self.btn_refresh_info.clicked.connect(self.refresh_info)
        info_btns.addWidget(self.btn_refresh_info)
        info_btns.addStretch(1)

        grp_ops = QGroupBox("Bakım İşlemleri")
        root.addWidget(grp_ops)
        ops_lay = QVBoxLayout(grp_ops)

        row1 = QHBoxLayout()
        ops_lay.addLayout(row1)

        self.btn_checkpoint = QPushButton("WAL Checkpoint (TRUNCATE)")
        self.btn_checkpoint.clicked.connect(self.wal_checkpoint)
        row1.addWidget(self.btn_checkpoint)

        self.btn_vacuum = QPushButton("VACUUM")
        self.btn_vacuum.clicked.connect(self.vacuum)
        row1.addWidget(self.btn_vacuum)

        row1.addStretch(1)

        row2 = QHBoxLayout()
        ops_lay.addLayout(row2)

        self.btn_migrate = QPushButton("Migrasyonları Uygula (Yedek Alarak)")
        self.btn_migrate.clicked.connect(self.apply_migrations)
        row2.addWidget(self.btn_migrate)

        self.btn_cleanup_backup_tables = QPushButton("Migrasyon Yedek Tablolarını Temizle")
        self.btn_cleanup_backup_tables.clicked.connect(self.cleanup_backup_tables)
        row2.addWidget(self.btn_cleanup_backup_tables)

        row2.addStretch(1)

        footer = QHBoxLayout()
        root.addLayout(footer)
        self.lbl_hint = QLabel("Not: Bazı işlemler uzun sürebilir.")
        footer.addWidget(self.lbl_hint)
        self.lbl_status = QLabel("")
        footer.addWidget(self.lbl_status)
        footer.addStretch(1)
        self.btn_close = QPushButton("Kapat")
        self.btn_close.clicked.connect(self.reject)
        footer.addWidget(self.btn_close)

        self.refresh_info()

    def _set_busy(self, busy: bool) -> None:
        try:
            self.lbl_status.setText("Uygulanıyor..." if busy else "")
        except Exception:
            pass
        for w in (
            self.btn_refresh_info,
            self.btn_checkpoint,
            self.btn_vacuum,
            self.btn_migrate,
            self.btn_cleanup_backup_tables,
            self.btn_close,
        ):
            try:
                w.setEnabled(not busy)
            except Exception:
                pass

    def refresh_info(self) -> None:
        try:
            with self._context.uow(readonly=True) as conn:
                info = self._context.maintenance_service.get_db_info(conn)
        except Exception as ex:
            QMessageBox.critical(self, "Hata", str(ex))
            return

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
        self.txt_info.setPlainText("\n".join(lines))

    def wal_checkpoint(self) -> None:
        if QMessageBox.question(self, "Onay", "WAL checkpoint çalıştırılsın mı?") != QMessageBox.StandardButton.Yes:
            return
        self._set_busy(True)

        def work():
            with self._context.uow() as conn:
                self._context.maintenance_service.wal_checkpoint(conn, mode="TRUNCATE")

        def ok(_res=None):
            self._set_busy(False)
            self.refresh_info()
            QMessageBox.information(self, "Bilgi", "WAL checkpoint tamamlandı")

        def err(tb: str):
            self._set_busy(False)
            self.refresh_info()
            show_error_with_details(self, "İşlem başarısız oldu.", tb)

        run_in_thread(work, ok, err)

    def vacuum(self) -> None:
        if QMessageBox.question(self, "Onay", "VACUUM çalıştırılsın mı? Bu işlem uzun sürebilir.") != QMessageBox.StandardButton.Yes:
            return
        self._set_busy(True)

        def work():
            with self._context.uow() as conn:
                self._context.maintenance_service.vacuum(conn)

        def ok(_res=None):
            self._set_busy(False)
            self.refresh_info()
            QMessageBox.information(self, "Bilgi", "VACUUM tamamlandı")

        def err(tb: str):
            self._set_busy(False)
            self.refresh_info()
            show_error_with_details(self, "İşlem başarısız oldu.", tb)

        run_in_thread(work, ok, err)

    def apply_migrations(self) -> None:
        if QMessageBox.question(self, "Onay", "Migrasyonlar yedek alınarak uygulanacak. Devam edilsin mi?") != QMessageBox.StandardButton.Yes:
            return
        self._set_busy(True)

        def work():
            with self._context.uow() as conn:
                return self._context.maintenance_service.apply_migrations_with_backup(conn)

        def ok(res):
            self._set_busy(False)
            self.refresh_info()
            try:
                ver, bpath = res
            except Exception:
                ver, bpath = None, None
            msg = f"Migrasyon tamamlandı. Sürüm: {ver or '?'}"
            if bpath:
                msg += f"\nYedek: {bpath}"
            QMessageBox.information(self, "Bilgi", msg)

        def err(tb: str):
            self._set_busy(False)
            self.refresh_info()
            show_error_with_details(self, "İşlem başarısız oldu.", tb)

        run_in_thread(work, ok, err)

    def cleanup_backup_tables(self) -> None:
        if QMessageBox.question(self, "Onay", "Migrasyon yedek tabloları temizlensin mi?") != QMessageBox.StandardButton.Yes:
            return
        self._set_busy(True)

        def work():
            with self._context.uow() as conn:
                self._context.maintenance_service.cleanup_migration_backup_tables(conn)

        def ok(_res=None):
            self._set_busy(False)
            self.refresh_info()
            QMessageBox.information(self, "Bilgi", "Temizlik tamamlandı")

        def err(tb: str):
            self._set_busy(False)
            self.refresh_info()
            show_error_with_details(self, "İşlem başarısız oldu.", tb)

        run_in_thread(work, ok, err)
