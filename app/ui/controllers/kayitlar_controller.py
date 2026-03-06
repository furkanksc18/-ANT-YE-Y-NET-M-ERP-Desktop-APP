from __future__ import annotations

from app.context import AppContext
from app.utils import normalize_date
from app.ui.views.kayitlar_view import KayitlarView
from app.use_cases import odeme_use_cases
from app.use_cases import yevmiye_use_cases

def refresh_v2(context: AppContext, view: KayitlarView) -> None:
    start_in = (view.get_filter_start() or "").strip()
    end_in = (view.get_filter_end() or "").strip()
    start = normalize_date(start_in) if start_in else None
    end = normalize_date(end_in) if end_in else None
    worker = (view.get_filter_worker() or "").strip() or None
    site = (view.get_filter_site() or "").strip() or None

    with context.uow(readonly=True) as conn:
        view.clear_tree("y")
        uniq_tc: set[tuple[str, str]] = set()
        for row in context.yevmiye_service.listele(conn, start, end, worker, site):
            try:
                row_ui = (row[0], row[1], row[2], row[3], row[5])
            except Exception:
                row_ui = row
            view.insert_tree_row("y", row_ui)
            try:
                t = str(row[1] or "").strip()
                c = str(row[2] or "").strip()
                if t and c:
                    uniq_tc.add((t, c))
            except Exception:
                pass

        total_y_count = len(uniq_tc)
        total_hy_count = 0.0

        worker_counts: dict[str, int] = {}
        for _, c in uniq_tc:
            worker_counts[c] = worker_counts.get(c, 0) + 1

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

        view.clear_tree("o")
        total_o = 0.0
        for row in context.odeme_service.listele(conn, start, end, worker):
            view.insert_tree_row("o", row)
            try:
                total_o += float(row[5] or 0)
            except Exception:
                pass

        view.clear_tree("h")
        for row in context.harici_service.listele(conn, worker, site):
            view.insert_tree_row("h", row)

        view.clear_tree("hy")
        try:
            for row in context.harici_yevmiye_service.listele(conn, worker):
                view.insert_tree_row("hy", row)
                try:
                    c = str(row[1] or "").strip()
                    n = float(row[2] or 0)
                    total_hy_count += n
                    if c:
                        worker_counts[c] = worker_counts.get(c, 0) + int(n)
                except Exception:
                    pass
        except Exception:
            pass

    view.set_label_text("lbl_y_kayitli_sum", f"Kayıtlı Yevmiye: {int(total_y_count)}")
    view.set_label_text("lbl_y_harici_sum", f"Harici Yevmiye: {int(total_hy_count)}")
    view.set_label_text("lbl_y_sum", f"Toplam Yevmiye: {int(total_y_count + total_hy_count)}")

    if worker_counts:
        total_tutar = 0.0
        try:
            with context.uow(readonly=True) as conn:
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

    view.set_label_text("lbl_t_sum", f"Toplam Tutar: {total_tutar:,.2f} ₺")
    view.set_label_text("lbl_o_sum", f"Toplam Ödeme: {total_o:,.2f} ₺")
    view.set_label_text("lbl_n_sum", f"Net: {total_tutar - total_o:,.2f} ₺")

def export_current_csv_v2(context: AppContext, view: KayitlarView) -> None:
    try:
        for key, cols, default in (
            ("y", ("Id", "Tarih", "Çalışan", "Şantiye", "Açıklama"), "yevmiyeler_filtre.csv"),
            ("o", ("Id", "Tarih", "Çalışan Adı", "Ödeme Yöntemi", "Açıklama", "Tutar"), "odemeler_filtre.csv"),
            ("hy", ("Id", "Çalışan", "Yevmiye Sayısı"), "harici_yevmiyeler_filtre.csv"),
            ("h", ("Id", "Çalışan", "Şantiye", "İş Kalemi", "Açıklama", "Birim", "Metraj", "Birim Fiyatı"), "harici_isler_filtre.csv"),
        ):
            rows = view.get_tree_rows(key)
            if not rows:
                continue
            path = view.ask_save_path(default)
            if not path:
                continue
            import csv as _csv

            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                w = _csv.writer(f)
                w.writerow(cols)
                for r in rows:
                    w.writerow(r)
    except Exception as ex:
        view.show_error("Hata", str(ex))

def delete_selected_v2(context: AppContext, view: KayitlarView) -> None:
    tab = int(view.get_current_tab_index() or 0)
    key_map = {0: "y", 1: "o", 2: "hy", 3: "h", 4: "c"}
    key = key_map.get(tab, "y")
    ids = view.get_selected_ids(key)
    if not ids:
        view.show_warning("Uyarı", "Lütfen bir kayıt seçin.")
        return
    if not view.ask_yes_no("Onay", f"{len(ids)} kayıt silinecek. Onaylıyor musunuz?"):
        return
    try:
        if tab == 0:
            yevmiye_use_cases.delete_yevmiye(context, ids)
        elif tab == 1:
            odeme_use_cases.delete_odeme(context, ids)
        elif tab == 2:
            with context.uow() as conn:
                context.harici_yevmiye_service.sil_many(conn, ids)
        elif tab == 3:
            with context.uow() as conn:
                context.harici_service.sil_many(conn, ids)
        else:
            view.open_edit_calisan()
            return
        refresh_v2(context, view)
    except Exception as ex:
        view.show_error("Hata", str(ex))

def edit_selected_v2(context: AppContext, view: KayitlarView) -> None:
    tab = int(view.get_current_tab_index() or 0)
    key_map = {0: "y", 1: "o", 2: "hy", 3: "h", 4: "c"}
    key = key_map.get(tab, "y")
    rec_id = view.get_selected_single_id(key)
    if rec_id is None and tab != 4:
        view.show_warning("Uyarı", "Lütfen bir kayıt seçin.")
        return

    if tab == 0:
        view.open_edit_yevmiye(int(rec_id))
    elif tab == 1:
        view.open_edit_odeme(int(rec_id))
    elif tab == 2:
        view.open_edit_harici_yevmiye(int(rec_id))
    elif tab == 3:
        view.open_edit_harici_is(int(rec_id))
    else:
        view.open_edit_calisan()
