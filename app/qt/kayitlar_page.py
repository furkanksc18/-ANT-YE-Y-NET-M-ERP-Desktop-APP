from __future__ import annotations

import datetime as _dt

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QFormLayout,
    QLineEdit,
    QComboBox,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QMessageBox,
    QDialog,
    QFileDialog,
    QLabel,
)

from app.context import AppContext
from app.db import DB_PATH
from app.qt.add_dialogs import AddCalisanDialog
from app.qt.edit_dialogs import EditHariciIsDialog, EditHariciYevmiyeDialog, EditOdemeDialog, EditYevmiyeDialog
from app.qt.edit_dialogs import EditCalisanDialog
from app.use_cases import odeme_use_cases
from app.use_cases import yevmiye_use_cases
from app.utils import normalize_date

from app.services import export_rapor


class KayitlarPage(QWidget):
    def __init__(self, context: AppContext, parent: QWidget | None = None):
        super().__init__(parent)
        self._context = context
        self._mode = "y"

        root = QVBoxLayout(self)
        root.setAlignment(Qt.AlignmentFlag.AlignTop)

        filter_row = QHBoxLayout()
        root.addLayout(filter_row)

        form = QFormLayout()
        filter_row.addLayout(form, 1)

        self.edit_start = QLineEdit()
        self.edit_end = QLineEdit()
        try:
            today = _dt.datetime.today().strftime("%Y-%m-%d")
            self.edit_start.setText("")
            self.edit_end.setText(today)
        except Exception:
            pass

        self.cmb_worker = QComboBox()
        self.cmb_worker.setEditable(False)
        self.cmb_site = QComboBox()
        self.cmb_site.setEditable(False)

        form.addRow("Başlangıç", self.edit_start)
        form.addRow("Bitiş", self.edit_end)
        form.addRow("Çalışan", self.cmb_worker)
        form.addRow("Şantiye", self.cmb_site)

        btns = QVBoxLayout()
        filter_row.addLayout(btns)

        self.btn_refresh = QPushButton("Yenile")
        self.btn_refresh.clicked.connect(self.refresh)
        btns.addWidget(self.btn_refresh)

        self.btn_edit = QPushButton("Düzenle")
        self.btn_edit.clicked.connect(self.edit_selected)
        btns.addWidget(self.btn_edit)

        self.btn_add_calisan = QPushButton("Yeni Çalışan")
        self.btn_add_calisan.clicked.connect(self.add_calisan)
        btns.addWidget(self.btn_add_calisan)

        self.btn_export = QPushButton("CSV Dışa Aktar")
        self.btn_export.clicked.connect(self.export_csv)
        btns.addWidget(self.btn_export)

        self.btn_export_excel = QPushButton("Excel Dışa Aktar")
        self.btn_export_excel.clicked.connect(self.export_excel)
        btns.addWidget(self.btn_export_excel)

        self.btn_export_taseron_excel = QPushButton("Taşeron Excel")
        self.btn_export_taseron_excel.clicked.connect(self.export_taseron_excel)
        btns.addWidget(self.btn_export_taseron_excel)

        self.btn_delete = QPushButton("Seçileni Sil")
        self.btn_delete.clicked.connect(self.delete_selected)
        btns.addWidget(self.btn_delete)

        self.btn_reload_lookups = QPushButton("Listeleri Yenile")
        self.btn_reload_lookups.clicked.connect(self.refresh_lookups)
        btns.addWidget(self.btn_reload_lookups)

        btns.addStretch(1)

        self.tabs = QTabWidget()
        self.tabs.currentChanged.connect(self._on_tab_changed)
        root.addWidget(self.tabs, 0)

        summary = QHBoxLayout()
        root.addLayout(summary)
        self.lbl_y_kayitli = QLabel("Kayıtlı Yevmiye: 0")
        self.lbl_y_harici = QLabel("Harici Yevmiye: 0")
        self.lbl_h_sum = QLabel("Harici İşler: 0,00 ₺")
        self.lbl_o_sum = QLabel("Toplam Ödeme: 0,00 ₺")
        self.lbl_n_sum = QLabel("Net: 0,00 ₺")
        summary.addWidget(self.lbl_y_kayitli)
        summary.addWidget(self.lbl_y_harici)
        summary.addWidget(self.lbl_h_sum)
        summary.addStretch(1)
        summary.addWidget(self.lbl_o_sum)
        summary.addWidget(self.lbl_n_sum)

        self.table = QTableWidget(0, 5)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.itemDoubleClicked.connect(lambda _it: self.edit_selected())
        root.addWidget(self.table, 1)

        self.tabs.addTab(QWidget(), "Yevmiye")
        self.tabs.addTab(QWidget(), "Ödemeler")
        self.tabs.addTab(QWidget(), "Harici Yevmiye")
        self.tabs.addTab(QWidget(), "Harici İşler")
        self.tabs.addTab(QWidget(), "Çalışanlar")
        self._apply_mode("y")

        self.refresh_lookups()
        self.refresh()

    def export_excel(self) -> None:
        if self._mode not in ("y", "o"):
            QMessageBox.information(
                self,
                "Bilgi",
                "Excel dışa aktarma şu an sadece Yevmiye ve Ödemeler sekmelerinde destekleniyor.",
            )
            return

        start_in = str(self.edit_start.text() or "").strip()
        end_in = str(self.edit_end.text() or "").strip()
        worker_in = str(self.cmb_worker.currentText() or "").strip()
        site_in = str(self.cmb_site.currentText() or "").strip()

        start = normalize_date(start_in) if start_in else None
        end = normalize_date(end_in) if end_in else None
        worker = worker_in or None
        site = (site_in or None) if self._mode == "y" else None

        default_name = "YevmiyecilerExport_filtre.xlsx" if self._mode == "y" else "OdemelerExport_filtre.xlsx"
        path, _ = QFileDialog.getSaveFileName(self, "Excel Rapor Kaydet", default_name, "Excel Files (*.xlsx)")
        if not path:
            return

        try:
            export_rapor.export_excel(
                DB_PATH,
                "yevmiyeler",
                path,
                "odemeler",
                unvan="Yevmiyeci",
                start_date=start,
                end_date=end,
                worker=worker,
                site=site,
            )
            QMessageBox.information(self, "Başarılı", f"Rapor oluşturuldu:\n{path}")
        except Exception as ex:
            QMessageBox.critical(self, "Hata", str(ex))

    def export_taseron_excel(self) -> None:
        if self._mode != "y":
            QMessageBox.information(self, "Bilgi", "Taşeron Excel dışa aktarma şu an sadece Yevmiye sekmesinde destekleniyor.")
            return

        start_in = str(self.edit_start.text() or "").strip()
        end_in = str(self.edit_end.text() or "").strip()
        worker_in = str(self.cmb_worker.currentText() or "").strip()
        site_in = str(self.cmb_site.currentText() or "").strip()

        start = normalize_date(start_in) if start_in else None
        end = normalize_date(end_in) if end_in else None
        worker = worker_in or None
        site = site_in or None

        default_name = "TaseronExport_filtre.xlsx"
        path, _ = QFileDialog.getSaveFileName(self, "Excel Rapor Kaydet", default_name, "Excel Files (*.xlsx)")
        if not path:
            return

        try:
            export_rapor.export_excel(
                DB_PATH,
                "yevmiyeler",
                path,
                "odemeler",
                unvan="Taşeron",
                start_date=start,
                end_date=end,
                worker=worker,
                site=site,
            )
            QMessageBox.information(self, "Başarılı", f"Rapor oluşturuldu:\n{path}")
        except Exception as ex:
            QMessageBox.critical(self, "Hata", str(ex))

    def edit_selected(self) -> None:
        ids = self._selected_ids()
        if not ids:
            QMessageBox.warning(self, "Uyarı", "Lütfen bir kayıt seçin.")
            return
        if len(ids) != 1:
            QMessageBox.warning(self, "Uyarı", "Lütfen tek bir kayıt seçin.")
            return

        rec_id = int(ids[0])
        if self._mode == "y":
            dlg = EditYevmiyeDialog(self._context, rec_id, parent=self)
            if dlg.exec() == QDialog.DialogCode.Accepted:
                self.refresh_lookups()
                self.refresh()
            return
        if self._mode == "o":
            dlg = EditOdemeDialog(self._context, rec_id, parent=self)
            if dlg.exec() == QDialog.DialogCode.Accepted:
                self.refresh_lookups()
                self.refresh()
            return

        if self._mode == "hy":
            dlg = EditHariciYevmiyeDialog(self._context, rec_id, parent=self)
            if dlg.exec() == QDialog.DialogCode.Accepted:
                self.refresh_lookups()
                self.refresh()
            return

        if self._mode == "h":
            dlg = EditHariciIsDialog(self._context, rec_id, parent=self)
            if dlg.exec() == QDialog.DialogCode.Accepted:
                self.refresh_lookups()
                self.refresh()
            return

        if self._mode == "c":
            dlg = EditCalisanDialog(self._context, rec_id, parent=self)
            if dlg.exec() == QDialog.DialogCode.Accepted:
                self.refresh_lookups()
                self.refresh()
            return

        QMessageBox.information(self, "Bilgi", "Bu sekme için düzenleme henüz eklenmedi.")

    def export_csv(self) -> None:
        headers = [self.table.horizontalHeaderItem(i).text() for i in range(self.table.columnCount())]
        mode_default = {
            "y": "yevmiyeler_filtre.csv",
            "o": "odemeler_filtre.csv",
            "hy": "harici_yevmiyeler_filtre.csv",
            "h": "harici_isler_filtre.csv",
        }
        default_name = mode_default.get(self._mode, "kayitlar.csv")
        path, _ = QFileDialog.getSaveFileName(self, "CSV Kaydet", default_name, "CSV Files (*.csv)")
        if not path:
            return

        try:
            import csv as _csv

            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                w = _csv.writer(f)
                w.writerow(headers)
                for r in range(self.table.rowCount()):
                    row = []
                    for c in range(self.table.columnCount()):
                        it = self.table.item(r, c)
                        row.append(str(it.text() if it is not None else ""))
                    w.writerow(row)
        except Exception as ex:
            QMessageBox.critical(self, "Hata", str(ex))

    def _on_tab_changed(self, idx: int) -> None:
        if idx == 1:
            self._apply_mode("o")
        elif idx == 2:
            self._apply_mode("hy")
        elif idx == 3:
            self._apply_mode("h")
        elif idx == 4:
            self._apply_mode("c")
        else:
            self._apply_mode("y")

    def _apply_mode(self, mode: str) -> None:
        self._mode = mode
        if mode == "o":
            self.table.setColumnCount(6)
            self.table.setHorizontalHeaderLabels(["Id", "Tarih", "Çalışan", "Yöntem", "Açıklama", "Tutar"])
            self.cmb_site.setEnabled(False)
            self.edit_start.setEnabled(True)
            self.edit_end.setEnabled(True)
        elif mode == "hy":
            self.table.setColumnCount(3)
            self.table.setHorizontalHeaderLabels(["Id", "Çalışan", "Yevmiye Sayısı"])
            self.cmb_site.setEnabled(False)
            self.edit_start.setEnabled(False)
            self.edit_end.setEnabled(False)
        elif mode == "h":
            self.table.setColumnCount(8)
            self.table.setHorizontalHeaderLabels(
                ["Id", "Çalışan", "Şantiye", "İş Kalemi", "Açıklama", "Birim", "Metraj", "Birim Fiyatı"]
            )
            self.cmb_site.setEnabled(True)
            self.edit_start.setEnabled(False)
            self.edit_end.setEnabled(False)
        elif mode == "c":
            self.table.setColumnCount(4)
            self.table.setHorizontalHeaderLabels(["Id", "Ad", "Unvan", "Yevmiye Fiyatı"])
            self.cmb_site.setEnabled(False)
            self.edit_start.setEnabled(False)
            self.edit_end.setEnabled(False)
        else:
            self.table.setColumnCount(5)
            self.table.setHorizontalHeaderLabels(["Id", "Tarih", "Çalışan", "Şantiye", "Açıklama"])
            self.cmb_site.setEnabled(True)
            self.edit_start.setEnabled(True)
            self.edit_end.setEnabled(True)
        self.refresh()

    def _selected_ids(self) -> list[int]:
        ids: list[int] = []
        try:
            sel_rows = {ix.row() for ix in self.table.selectionModel().selectedRows()}
        except Exception:
            sel_rows = set()
        for r in sorted(sel_rows):
            it = self.table.item(r, 0)
            if it is None:
                continue
            try:
                ids.append(int(str(it.text() or "0")))
            except Exception:
                continue
        return ids

    def delete_selected(self) -> None:
        ids = self._selected_ids()
        if not ids:
            QMessageBox.warning(self, "Uyarı", "Lütfen bir kayıt seçin.")
            return
        if QMessageBox.question(self, "Onay", f"{len(ids)} kayıt silinecek. Onaylıyor musunuz?") != QMessageBox.StandardButton.Yes:
            return
        try:
            if self._mode == "o":
                odeme_use_cases.delete_odeme(self._context, ids)
            elif self._mode == "hy":
                with self._context.uow() as conn:
                    self._context.harici_yevmiye_service.sil_many(conn, ids)
            elif self._mode == "h":
                with self._context.uow() as conn:
                    self._context.harici_service.sil_many(conn, ids)
            elif self._mode == "c":
                with self._context.uow() as conn:
                    for cid in ids:
                        self._context.calisan_service.sil(conn, int(cid))
            else:
                yevmiye_use_cases.delete_yevmiye(self._context, ids)
        except Exception as ex:
            QMessageBox.critical(self, "Hata", str(ex))
            return
        self.refresh()

    def add_calisan(self) -> None:
        if self._mode != "c":
            QMessageBox.information(self, "Bilgi", "Yeni çalışan ekleme şu an sadece Çalışanlar sekmesinde destekleniyor.")
            return
        dlg = AddCalisanDialog(self._context, parent=self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.refresh_lookups()
            self.refresh()

    def refresh_lookups(self) -> None:
        try:
            with self._context.uow(readonly=True) as conn:
                calisanlar = self._context.calisan_service.list_names(conn)
                santiyeler = self._context.santiye_service.list_names(conn)
        except Exception:
            calisanlar = []
            santiyeler = []

        self.cmb_worker.blockSignals(True)
        try:
            self.cmb_worker.clear()
            self.cmb_worker.addItem("")
            self.cmb_worker.addItems([str(x) for x in (calisanlar or [])])
        finally:
            self.cmb_worker.blockSignals(False)

        self.cmb_site.blockSignals(True)
        try:
            self.cmb_site.clear()
            self.cmb_site.addItem("")
            self.cmb_site.addItems([str(x) for x in (santiyeler or [])])
        finally:
            self.cmb_site.blockSignals(False)

    def refresh(self) -> None:
        start_in = str(self.edit_start.text() or "").strip()
        end_in = str(self.edit_end.text() or "").strip()
        worker = str(self.cmb_worker.currentText() or "").strip() or None
        site = str(self.cmb_site.currentText() or "").strip() or None

        if self._mode == "hy" and not worker:
            self.table.setRowCount(0)
            QMessageBox.warning(self, "Uyarı", "Harici Yevmiye için lütfen çalışan seçin.")
            return

        start = normalize_date(start_in) if start_in else None
        end = normalize_date(end_in) if end_in else None

        self._update_summary(start, end, worker, site)

        with self._context.uow(readonly=True) as conn:
            if self._mode == "o":
                try:
                    rows = list(self._context.odeme_service.listele(conn, start, end, worker))
                except Exception as ex:
                    QMessageBox.critical(self, "Hata", str(ex))
                    return
            elif self._mode == "hy":
                try:
                    rows = list(self._context.harici_yevmiye_service.listele(conn, worker))
                except Exception as ex:
                    QMessageBox.critical(self, "Hata", str(ex))
                    return
            elif self._mode == "h":
                try:
                    rows = list(self._context.harici_service.listele(conn, worker, site))
                except Exception as ex:
                    QMessageBox.critical(self, "Hata", str(ex))
                    return
            elif self._mode == "c":
                try:
                    rows = list(self._context.calisan_service.list_all(conn))
                except Exception as ex:
                    QMessageBox.critical(self, "Hata", str(ex))
                    return
            else:
                try:
                    rows = list(self._context.yevmiye_service.listele(conn, start, end, worker, site))
                except Exception as ex:
                    QMessageBox.critical(self, "Hata", str(ex))
                    return

        self.table.setRowCount(0)
        for row in rows:
            if self._mode == "o":
                try:
                    rid = row[0]
                    tarih = row[1]
                    calisan = row[2]
                    tur = row[3]
                    aciklama = row[4]
                    tutar = row[5]
                    vals = [rid, tarih, calisan, tur, aciklama, tutar]
                except Exception:
                    vals = list(row)
                    while len(vals) < 6:
                        vals.append("")
                    vals = vals[:6]
            elif self._mode == "hy":
                try:
                    rid = row[0]
                    calisan = row[1]
                    sayi = row[2]
                    vals = [rid, calisan, sayi]
                except Exception:
                    vals = list(row)
                    while len(vals) < 3:
                        vals.append("")
                    vals = vals[:3]
            elif self._mode == "h":
                try:
                    rid = row[0]
                    calisan = row[1]
                    santiye = row[2]
                    is_kalemi = row[3]
                    aciklama = row[4]
                    birim = row[5]
                    metraj = row[6]
                    bfiyat = row[7]
                    vals = [rid, calisan, santiye, is_kalemi, aciklama, birim, metraj, bfiyat]
                except Exception:
                    vals = list(row)
                    while len(vals) < 8:
                        vals.append("")
                    vals = vals[:8]
            elif self._mode == "c":
                try:
                    rid = row[0]
                    ad = row[1]
                    unvan = row[2]
                    fiyat = row[3]
                    vals = [rid, ad, unvan, fiyat]
                except Exception:
                    vals = list(row)
                    while len(vals) < 4:
                        vals.append("")
                    vals = vals[:4]
            else:
                try:
                    rid = row[0]
                    tarih = row[1]
                    calisan = row[2]
                    santiye = row[3]
                    aciklama = row[5]
                    vals = [rid, tarih, calisan, santiye, aciklama]
                except Exception:
                    vals = list(row)
                    while len(vals) < 5:
                        vals.append("")
                    vals = vals[:5]

            r = self.table.rowCount()
            self.table.insertRow(r)
            for c, v in enumerate(vals):
                it = QTableWidgetItem(str(v if v is not None else ""))
                if c == 0:
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.table.setItem(r, c, it)

        try:
            self.table.resizeColumnsToContents()
        except Exception:
            pass

    def _update_summary(self, start: str | None, end: str | None, worker: str | None, site: str | None) -> None:
        try:
            with self._context.uow(readonly=True) as conn:
                uniq_tc: set[tuple[str, str]] = set()
                for row in self._context.yevmiye_service.listele(conn, start, end, worker, site):
                    try:
                        t = str(row[1] or "").strip()
                        c = str(row[2] or "").strip()
                        if t and c:
                            uniq_tc.add((t, c))
                    except Exception:
                        continue
                total_y_count = len(uniq_tc)

                worker_counts: dict[str, int] = {}
                for _, c in uniq_tc:
                    worker_counts[c] = worker_counts.get(c, 0) + 1

                total_hy_count = 0.0
                try:
                    for row in self._context.harici_yevmiye_service.listele(conn, worker):
                        try:
                            c = str(row[1] or "").strip()
                            n = float(row[2] or 0)
                            total_hy_count += n
                            if c:
                                worker_counts[c] = worker_counts.get(c, 0) + int(n)
                        except Exception:
                            continue
                except Exception:
                    pass

                total_tutar = 0.0
                if worker_counts:
                    try:
                        cur = conn.cursor()
                        qs = ",".join(["?"] * len(worker_counts))
                        cur.execute(f"SELECT ad, yevmiye_fiyati FROM calisanlar WHERE ad IN ({qs})", list(worker_counts.keys()))
                        price_map = {str(r[0]): (float(r[1]) if r[1] is not None else 0.0) for r in cur.fetchall()}
                    except Exception:
                        price_map = {}
                    for name, cnt in worker_counts.items():
                        try:
                            total_tutar += float(price_map.get(name, 0.0)) * float(cnt)
                        except Exception:
                            pass

                total_o = 0.0
                try:
                    for row in self._context.odeme_service.listele(conn, start, end, worker):
                        try:
                            total_o += float(row[5] or 0)
                        except Exception:
                            pass
                except Exception:
                    pass

                total_h = 0.0
                try:
                    for row in self._context.harici_service.listele(conn, worker, site):
                        try:
                            metraj = float(row[6] or 0)
                        except Exception:
                            metraj = 0.0
                        try:
                            bf = float(row[7] or 0)
                        except Exception:
                            bf = 0.0
                        total_h += metraj * bf
                except Exception:
                    pass

            self.lbl_y_kayitli.setText(f"Kayıtlı Yevmiye: {int(total_y_count)}")
            self.lbl_y_harici.setText(f"Harici Yevmiye: {int(total_hy_count)}")
            self.lbl_h_sum.setText(f"Harici İşler: {total_h:,.2f} ₺")
            self.lbl_o_sum.setText(f"Toplam Ödeme: {total_o:,.2f} ₺")
            self.lbl_n_sum.setText(f"Net: {total_tutar - total_o + total_h:,.2f} ₺")
        except Exception:
            pass
