#!/usr/bin/env python3
import argparse
import os
import sqlite3
from typing import Optional

import pandas as pd
import logging

logger = logging.getLogger(__name__)


def _table_has_column(conn: sqlite3.Connection, table: str, col: str) -> bool:
    return True


def get_worker_price(conn: sqlite3.Connection, worker: str) -> Optional[float]:
    cur = conn.cursor()
    cur.execute('SELECT yevmiye_fiyati FROM calisanlar WHERE ad = ? LIMIT 1', (worker,))
    r = cur.fetchone()
    if not r:
        return None
    return r[0]


def _resolve_main_table(conn: sqlite3.Connection, preferred: str) -> str:
    return "yevmiyeler"


def _resolve_harici_table(conn: sqlite3.Connection) -> str:
    return "harici_yevmiyeler"


def get_distinct_workers(
    conn: sqlite3.Connection,
    table: str,
    unvan: str = "Yevmiyeci",
    *,
    payments_table: str | None = None,
) -> list[str]:
    cur = conn.cursor()
    main_table = _resolve_main_table(conn, table)
    harici_table = _resolve_harici_table(conn)
    # Check new harici_isler table
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='harici_isler'")
    has_his = cur.fetchone() is not None
    # Include workers who appear either in the main table or in harici table
    exists_parts = [f"EXISTS (SELECT 1 FROM {main_table} y WHERE y.calisan_id = c.id)"]
    if payments_table:
        exists_parts.append(f"EXISTS (SELECT 1 FROM {payments_table} o WHERE o.calisan_id = c.id)")
    if has_his:
        exists_parts.append("EXISTS (SELECT 1 FROM harici_isler h WHERE h.calisan_id = c.id)")
    else:
        exists_parts.append(f"EXISTS (SELECT 1 FROM {harici_table} h WHERE h.calisan_id = c.id)")
    exists_clause = " OR ".join(exists_parts)
    q = (
        "SELECT DISTINCT c.ad FROM calisanlar c "
        "WHERE c.ad IS NOT NULL AND TRIM(c.ad) <> '' AND c.unvan = ? AND (" + exists_clause + ") "
        "ORDER BY c.ad ASC"
    )
    cur.execute(q, (unvan,))
    rows = cur.fetchall()
    return [r[0] for r in rows]


def fetch_worker_df(
    conn: sqlite3.Connection,
    table: str,
    worker: str,
    *,
    start_date: str | None = None,
    end_date: str | None = None,
    site: str | None = None,
) -> pd.DataFrame:
    main_table = _resolve_main_table(conn, table)
    where = ["c.ad = ?"]
    params: list[object] = [worker]
    if start_date is not None:
        where.append('y."Tarih" >= ?')
        params.append(start_date)
    if end_date is not None:
        where.append('y."Tarih" <= ?')
        params.append(end_date)
    if site is not None:
        where.append("s.ad = ?")
        params.append(site)

    query = (
        "SELECT y.id AS Id, y.\"Tarih\", COALESCE(s.ad, '') AS \"Şantiye\", y.\"Açıklama\" "
        f"FROM {main_table} y "
        "JOIN calisanlar c ON c.id = y.calisan_id "
        "LEFT JOIN santiyeler s ON s.id = y.santiye_id "
        "WHERE "
        + " AND ".join(where)
        + " ORDER BY y.id ASC"
    )
    df = pd.read_sql_query(query, conn, params=tuple(params))
    # Ensure correct column order explicitly
    df = df[["Id", "Tarih", "Şantiye", "Açıklama"]]
    return df


def fetch_harici_isler_df(conn: sqlite3.Connection, worker: str, *, site: str | None = None) -> pd.DataFrame:
    # New Harici İşler table (no date)
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='harici_isler'")
    if cur.fetchone() is None:
        # fallback: empty
        return pd.DataFrame(columns=["Id","Şantiye","İş Kalemi","Açıklama","Birim","Metraj","Birim Fiyatı"])
    where = ["c.ad = ?"]
    params: list[object] = [worker]
    if site is not None:
        where.append("s.ad = ?")
        params.append(site)
    query = (
        "SELECT h.id AS Id, COALESCE(s.ad,'') AS \"Şantiye\", h.\"İş Kalemi\", h.\"Açıklama\", h.\"Birim\", h.\"Metraj\", h.\"Birim Fiyatı\" "
        "FROM harici_isler h "
        "JOIN calisanlar c ON c.id = h.calisan_id "
        "LEFT JOIN santiyeler s ON s.id = h.santiye_id "
        "WHERE "
        + " AND ".join(where)
        + " ORDER BY h.id ASC"
    )
    df = pd.read_sql_query(query, conn, params=tuple(params))
    return df


def fetch_harici_yevmiye_df(conn: sqlite3.Connection, worker: str) -> pd.DataFrame:
    # Legacy Harici Yevmiye(ler) table (no date): harici_yevmiyeler or harici_yevmiye
    cur = conn.cursor()
    table = _resolve_harici_table(conn)
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,))
    if cur.fetchone() is None:
        return pd.DataFrame(columns=["Id", "Yevmiye Sayısı"])
    query = f"""
        SELECT h.id AS Id,
               h.yevmiye_sayisi AS "Yevmiye Sayısı"
        FROM {table} h
        JOIN calisanlar c ON c.id = h.calisan_id
        WHERE c.ad = ?
        ORDER BY h.id ASC
    """
    df = pd.read_sql_query(query, conn, params=(worker,))
    try:
        df = df[["Id", "Yevmiye Sayısı"]]
    except Exception:
        pass
    return df


def fetch_payments_df(
    conn: sqlite3.Connection,
    payments_table: str,
    worker: str,
    *,
    start_date: str | None = None,
    end_date: str | None = None,
) -> pd.DataFrame:
    where = ["c.ad = ?"]
    params: list[object] = [worker]
    if start_date is not None:
        where.append('o."Tarih" >= ?')
        params.append(start_date)
    if end_date is not None:
        where.append('o."Tarih" <= ?')
        params.append(end_date)

    query = (
        "SELECT o.id AS Id, o.\"Tarih\", o.\"Ödeme Yöntemi\", o.\"Açıklama\", o.\"Tutar\" "
        f"FROM {payments_table} o "
        "JOIN calisanlar c ON c.id = o.calisan_id "
        "WHERE "
        + " AND ".join(where)
        + " ORDER BY o.id ASC"
    )
    df = pd.read_sql_query(query, conn, params=tuple(params))
    df = df[["Id", "Tarih", "Ödeme Yöntemi", "Açıklama", "Tutar"]]
    return df


def _sanitize_sheet_name(name: str, taken: set[str]) -> str:
    # Excel sheet name max 31 chars, no []:*?/\
    invalid = set('[]:*?/\\')
    safe = ''.join(c for c in str(name) if c not in invalid)
    if not safe.strip():
        safe = "Sheet"
    safe = safe[:31]
    base = safe
    i = 1
    while safe in taken:
        suffix = f"_{i}"
        safe = (base[: 31 - len(suffix)]) + suffix
        i += 1
    taken.add(safe)
    return safe


def export_excel(
    db_path: str,
    table: str,
    out_xlsx: str,
    payments_table: str,
    unvan: str = "Yevmiyeci",
    *,
    start_date: str | None = None,
    end_date: str | None = None,
    worker: str | None = None,
    site: str | None = None,
) -> str:
    if table not in {"yevmiye", "yevmiyeler"}:
        raise ValueError(f"Geçersiz tablo adı: {table}")
    if payments_table not in {"odemeler"}:
        raise ValueError(f"Geçersiz ödemeler tablo adı: {payments_table}")
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        fk_value = conn.execute("PRAGMA foreign_keys").fetchone()[0]
        if int(fk_value) != 1:
            raise RuntimeError("Foreign key enforcement could not be enabled.")

        logger.info(
            "Export start: db=%s table=%s payments=%s out=%s unvan=%s start=%s end=%s worker=%s site=%s",
            db_path,
            table,
            payments_table,
            out_xlsx,
            unvan,
            start_date,
            end_date,
            worker,
            site,
        )
        resolved_main = _resolve_main_table(conn, table)
        if worker is not None:
            workers = [worker]
        else:
            workers = get_distinct_workers(conn, resolved_main, unvan, payments_table=payments_table)
        logger.info("Export worker list prepared: main_table=%s workers_count=%d", resolved_main, len(workers))
        if not workers:
            raise SystemExit("Tabloda kayıt veya çalışana ait veri bulunamadı.")

        # Prepare writer
        wrote_any_sheet = False
        with pd.ExcelWriter(out_xlsx, engine="xlsxwriter") as writer:
            used_sheets: set[str] = set()
            summary_meta = []
            for w in workers:
                # fetch worker's daily price once per worker
                worker_price = get_worker_price(conn, w)
                df = fetch_worker_df(conn, resolved_main, w, start_date=start_date, end_date=end_date, site=site)
                har_df = fetch_harici_isler_df(conn, w, site=site)
                hy_df = fetch_harici_yevmiye_df(conn, w)
                pay_df = fetch_payments_df(conn, payments_table, w, start_date=start_date, end_date=end_date)
                logger.info("Exporting worker sheet: %s (yev=%d, harici=%d)", w, (0 if df is None else len(df)), (0 if har_df is None else len(har_df)))
                if df.empty and har_df.empty and hy_df.empty and pay_df.empty:
                    continue
                sheet = _sanitize_sheet_name(w, used_sheets)
                wrote_any_sheet = True

                # Convert dates for formatting
                df_dates = pd.to_datetime(df["Tarih"], errors="coerce") if not df.empty else df.get("Tarih")

                # Simple formatting: ensure worksheet exists, then set column widths and formats
                workbook = writer.book
                if sheet in writer.sheets:
                    worksheet = writer.sheets[sheet]
                else:
                    worksheet = workbook.add_worksheet(sheet)
                    writer.sheets[sheet] = worksheet
                # Formats
                header_fmt = workbook.add_format({"bold": True, "bg_color": "#E0E0E0", "border": 1})
                id_fmt = workbook.add_format({"bg_color": "#F0F0F0", "border": 1})
                cell_fmt = workbook.add_format({"border": 1})
                # Currency format using Excel's invariant tokens: thousands="," decimal="."
                money_fmt = workbook.add_format({"num_format": "[$₺-41F]#,##0.00;-[$₺-41F]#,##0.00", "border": 1})
                title_fmt = workbook.add_format({"bold": True})
                title_center_fmt = workbook.add_format({"bold": True, "align": "center", "valign": "vcenter", "border": 1})
                title_dark_fmt = workbook.add_format({"bold": True, "align": "center", "valign": "vcenter", "border": 1, "bg_color": "#2C3E50", "font_color": "#FFFFFF"})
                employee_title_fmt = workbook.add_format({"bold": True, "align": "center", "valign": "vcenter", "border": 1, "bg_color": "#34495E", "font_color": "#FFFFFF"})
                label_right_fmt = workbook.add_format({"border": 1, "align": "right"})
                # Date format as requested: 'DD MMMM YYYY DDDD'
                date_fmt = workbook.add_format({"num_format": "DD MMMM YYYY DDDD", "border": 1})
                # Group formats for same-date shading
                group_fmts = [
                    workbook.add_format({"bg_color": "#FFF9C4", "border": 1}),  # light yellow
                    workbook.add_format({"bg_color": "#C8E6C9", "border": 1}),  # light green
                    workbook.add_format({"bg_color": "#BBDEFB", "border": 1}),  # light blue
                    workbook.add_format({"bg_color": "#FFE0B2", "border": 1}),  # light orange
                ]
                date_group_fmts = [
                    workbook.add_format({"bg_color": "#FFF9C4", "num_format": "DD MMMM YYYY DDDD", "border": 1}),
                    workbook.add_format({"bg_color": "#C8E6C9", "num_format": "DD MMMM YYYY DDDD", "border": 1}),
                    workbook.add_format({"bg_color": "#BBDEFB", "num_format": "DD MMMM YYYY DDDD", "border": 1}),
                    workbook.add_format({"bg_color": "#FFE0B2", "num_format": "DD MMMM YYYY DDDD", "border": 1}),
                ]

                # Set reasonable widths (no column-level formats to avoid infinite borders)
                widths = {
                    "A": 8,   # Id
                    "B": 22,  # Tarih (Yevmiye)
                    "C": 24,  # Şantiye
                    "D": 40,  # Açıklama
                    "E": 18,  # Analiz/Özet değer kolonu
                    "F": 14,  # Metraj (Harici İşler)
                    "G": 16,  # Birim Fiyatı (Harici İşler)
                    "H": 18,  # Toplam (Harici İşler)
                }
                for col, width in widths.items():
                    worksheet.set_column(f"{col}:{col}", width)

                # Title merged row at very top
                worksheet.merge_range(0, 0, 0, 4, str(w).upper(), employee_title_fmt)

                # Harici İşler / Harici Yevmiye blocks (no date)
                yev_title_row = 1
                yev_header_row = 2
                yev_start = 3
                cur_row = 1
                har_sum_start = None
                har_sum_end = None
                hy_sum_start = None
                hy_sum_end = None
                if not har_df.empty:
                    har_title_row = cur_row
                    worksheet.merge_range(har_title_row, 0, har_title_row, 7, "Harici İşler", title_dark_fmt)
                    har_header_row = har_title_row + 1
                    # Write headers for harici işler (with Toplam)
                    har_headers = ["Id","Şantiye","İş Kalemi","Açıklama","Birim","Metraj","Birim Fiyatı","Toplam"]
                    for col_idx, col_name in enumerate(har_headers):
                        worksheet.write(har_header_row, col_idx, col_name, header_fmt)
                    # Write harici data (without Toplam) just below header
                    har_start = har_header_row + 1
                    har_df.to_excel(writer, sheet_name=sheet, index=False, startrow=har_start, startcol=0, header=False)
                    har_n = len(har_df)
                    # Fill Id and numeric formatting, and write formula for Toplam = Metraj * Birim Fiyatı
                    for r in range(har_n):
                        # Id with id_fmt
                        id_val = har_df.iloc[r, 0]
                        worksheet.write(har_start + r, 0, "" if pd.isna(id_val) else int(id_val), id_fmt)
                        # Metraj (F) as number if provided
                        try:
                            mval = har_df.iloc[r, 5]
                            if pd.notna(mval):
                                worksheet.write_number(har_start + r, 5, float(mval), cell_fmt)
                        except Exception:
                            pass
                        # Birim Fiyatı (G) as money
                        try:
                            bval = har_df.iloc[r, 6]
                            if pd.notna(bval):
                                worksheet.write_number(har_start + r, 6, float(bval), money_fmt)
                        except Exception:
                            pass
                        # Toplam (H) formula
                        row1 = har_start + r + 1
                        worksheet.write_formula(har_start + r, 7, f'=IFERROR(F{row1}*G{row1},0)', money_fmt)
                    # Total row for harici işler (merged A:H)
                    har_total_row = har_start + har_n
                    har_sum_start = har_start + 1
                    har_sum_end = har_start + har_n
                    formula_har = (
                        f'="Harici İşler Toplam: " & TEXT(SUM(H{har_sum_start}:H{har_sum_end}),"[$₺-41F]#,##0.00;-[$₺-41F]#,##0.00")'
                    )
                    worksheet.merge_range(har_total_row, 0, har_total_row, 7, formula_har, title_center_fmt)

                    cur_row = har_total_row + 2

                # Harici Yevmiye block (no date)
                if not hy_df.empty:
                    hy_title_row = cur_row
                    worksheet.merge_range(hy_title_row, 0, hy_title_row, 4, "Harici Yevmiye", title_dark_fmt)
                    hy_header_row = hy_title_row + 1
                    hy_headers = ["Id", "Yevmiye Sayısı"]
                    for col_idx, col_name in enumerate(hy_headers):
                        worksheet.write(hy_header_row, col_idx, col_name, header_fmt)
                    hy_start = hy_header_row + 1
                    hy_df.to_excel(writer, sheet_name=sheet, index=False, startrow=hy_start, startcol=0, header=False)
                    hy_n = len(hy_df)
                    for r in range(hy_n):
                        # Id
                        id_val = hy_df.iloc[r, 0]
                        worksheet.write(hy_start + r, 0, "" if pd.isna(id_val) else int(id_val), id_fmt)
                        # yevmiye_sayisi
                        try:
                            sval = hy_df.iloc[r, 1]
                            worksheet.write_number(hy_start + r, 1, float(sval) if pd.notna(sval) else 0.0, cell_fmt)
                        except Exception:
                            worksheet.write(hy_start + r, 1, "", cell_fmt)

                    hy_total_row = hy_start + hy_n
                    hy_sum_start = hy_start + 1
                    hy_sum_end = hy_start + hy_n
                    formula_hy = (
                        f'="Harici Yevmiye Toplam: " & TEXT(SUM(B{hy_sum_start}:B{hy_sum_end}),"0")'
                    )
                    worksheet.merge_range(hy_total_row, 0, hy_total_row, 4, formula_hy, title_center_fmt)
                    cur_row = hy_total_row + 2

                # Now place Yevmiye section after harici blocks
                yev_title_row = cur_row
                yev_header_row = yev_title_row + 1
                yev_start = yev_header_row + 1

                # Yevmiye title
                worksheet.merge_range(yev_title_row, 0, yev_title_row, 4, "Yevmiye", title_dark_fmt)
                # Write yevmiye data
                df.to_excel(writer, sheet_name=sheet, index=False, startrow=yev_start, header=False)

                # Apply header format explicitly for yevmiye (no price column)
                for col_idx, col_name in enumerate(df.columns):
                    worksheet.write(yev_header_row, col_idx, col_name, header_fmt)

                # Shade rows by same Tarih and apply borders. Data starts at row 2 (Excel row 3 visually)
                if not df.empty:
                    date_col_idx = 1  # B column
                    # Count dates to decide coloring (only repeated dates get shading)
                    date_counts = df.iloc[:, date_col_idx].fillna("").value_counts().to_dict()
                    last_date = None
                    color_idx = -1
                    for r in range(len(df)):
                        cur_date = df.iloc[r, date_col_idx]
                        date_key = "" if pd.isna(cur_date) else str(cur_date)
                        repeated = date_counts.get(date_key, 0) > 1
                        if cur_date != last_date and repeated:
                            color_idx = (color_idx + 1) % len(group_fmts)
                        last_date = cur_date
                        # Id column (A)
                        id_val = df.iloc[r, 0]
                        worksheet.write(yev_start + r, 0, "" if pd.isna(id_val) else int(id_val), id_fmt)
                        # Other columns B.. (no numeric price column)
                        for c in range(1, len(df.columns)):
                            val = df.iloc[r, c]
                            if c == 1:  # Tarih column
                                ts = df_dates.iloc[r] if df_dates is not None else None
                                if pd.notna(ts):
                                    fmt = date_group_fmts[color_idx] if repeated else date_fmt
                                    worksheet.write_datetime(yev_start + r, c, pd.Timestamp(ts).to_pydatetime(), fmt)
                                else:
                                    fmt = group_fmts[color_idx] if repeated else cell_fmt
                                    worksheet.write(yev_start + r, c, "", fmt)
                            else:
                                fmt = group_fmts[color_idx] if repeated else cell_fmt
                                worksheet.write(yev_start + r, c, "" if pd.isna(val) else val, fmt)

                # Payments section
                try:
                    logger.info("Payments fetched for %s: %d rows", w, (0 if pay_df is None else len(pay_df)))
                except Exception:
                    pass
                if not pay_df.empty:
                    # After data and footer, compute payments section start
                    n = len(df)
                    footer_row = yev_start + n  # where footer line will be placed (0-based)
                    pay_title_row = footer_row + 2
                    pay_header_row = pay_title_row + 1
                    pay_start = pay_header_row + 1
                    # Title
                    worksheet.merge_range(pay_title_row, 0, pay_title_row, 4, "Ödemeler", title_dark_fmt)
                    # Convert payments dates
                    pay_dates = pd.to_datetime(pay_df["Tarih"], errors="coerce") if not pay_df.empty else pay_df.get("Tarih")
                    # Write payments table starting at pay_start (no headers, we'll draw them)
                    pay_df.to_excel(writer, sheet_name=sheet, index=False, startrow=pay_start, header=False)
                    # Header formatting for payments (at pay_header_row)
                    for col_idx, col_name in enumerate(pay_df.columns):
                        worksheet.write(pay_header_row, col_idx, col_name, header_fmt)
                    # Apply borders and formats for payments rows
                    for r in range(len(pay_df)):
                        for c in range(len(pay_df.columns)):
                            val = pay_df.iloc[r, c]
                            if c == 4:
                                worksheet.write_number(pay_start + r, c, float(val) if pd.notna(val) else 0.0, money_fmt)
                            elif c == 0:
                                worksheet.write(pay_start + r, c, "" if pd.isna(val) else int(val), id_fmt)
                            elif c == 1:  # Tarih column
                                ts = pay_dates.iloc[r]
                                if pd.notna(ts):
                                    worksheet.write_datetime(pay_start + r, c, pd.Timestamp(ts).to_pydatetime(), date_fmt)
                                else:
                                    worksheet.write(pay_start + r, c, "", cell_fmt)
                            else:
                                worksheet.write(pay_start + r, c, "" if pd.isna(val) else val, cell_fmt)

                    # Payments total row (merged across A:E)
                    pay_n = len(pay_df)
                    total_row = pay_start + pay_n  # first row after data
                    # Data rows in payments start at pay_start to (pay_start+pay_n-1)
                    # Convert to Excel 1-based row indexes
                    start_r = pay_start + 1
                    end_r = pay_start + pay_n
                    formula_pay = (
                        f'="Toplam Ödeme: " & TEXT(SUM(E{start_r}:E{end_r}),"[$₺-41F]#,##0.00;-[$₺-41F]#,##0.00")'
                    )
                    worksheet.merge_range(total_row, 0, total_row, 4, formula_pay, title_center_fmt)

                    # Analysis table after payments total
                    ana_title_row = total_row + 2
                    worksheet.merge_range(ana_title_row, 0, ana_title_row, 4, "Analiz", title_dark_fmt)
                    # Yevmiye footer Excel row (1-based)
                    yev_footer_excel = footer_row + 1
                    # 0) HARİCİ İŞLER TOPLAM TUTAR
                    rH = ana_title_row + 1
                    worksheet.merge_range(rH, 0, rH, 3, "HARİCİ İŞLER TOPLAM TUTAR", label_right_fmt)
                    if har_sum_start is not None and har_sum_end is not None:
                        formula_hsum = f'=SUM(H{har_sum_start}:H{har_sum_end})'
                        worksheet.write_formula(rH, 4, formula_hsum, money_fmt)
                    else:
                        worksheet.write_number(rH, 4, 0.0, money_fmt)
                    # 1) HARİCİ YEVMİYE TOPLAM (yevmiye_sayisi)
                    rHY = rH + 1
                    worksheet.merge_range(rHY, 0, rHY, 3, "HARİCİ YEVMİYE TOPLAM", label_right_fmt)
                    if hy_sum_start is not None and hy_sum_end is not None:
                        formula_hy_sum = f'=SUM(B{hy_sum_start}:B{hy_sum_end})'
                        worksheet.write_formula(rHY, 4, formula_hy_sum, cell_fmt)
                    else:
                        worksheet.write_number(rHY, 4, 0.0, cell_fmt)

                    # 2) TOPLAM YEVMİYE SAYISI (Yevmiye gün sayısı + Harici Yevmiye toplam)
                    r1 = rHY + 1
                    worksheet.merge_range(r1, 0, r1, 3, "TOPLAM YEVMİYE SAYISI", label_right_fmt)
                    rHYe = rHY + 1
                    formula_yev_count = f'=VALUE(SUBSTITUTE(A{yev_footer_excel},"Toplam Yevmiye Sayısı: ",""))+E{rHYe}'
                    worksheet.write_formula(r1, 4, formula_yev_count, cell_fmt)
                    # 3) YEVMİYE FİYATI (calisanlar.yevmiye_fiyati)
                    r2 = r1 + 1
                    worksheet.merge_range(r2, 0, r2, 3, "YEVMİYE FİYATI", label_right_fmt)
                    if worker_price is not None:
                        try:
                            worksheet.write_number(r2, 4, float(worker_price), money_fmt)
                        except Exception:
                            worksheet.write_blank(r2, 4, None, money_fmt)
                    else:
                        worksheet.write_blank(r2, 4, None, money_fmt)
                    # 4) TOPLAM TUTAR = r1 * r2 + rH
                    r3 = r2 + 1
                    worksheet.merge_range(r3, 0, r3, 3, "TOPLAM TUTAR", label_right_fmt)
                    rHe = rH + 1
                    r1e = r1 + 1
                    r2e = r2 + 1
                    formula_total = f'=E{r1e}*E{r2e}+E{rHe}'
                    worksheet.write_formula(r3, 4, formula_total, money_fmt)
                    # 5) ÖDENEN TUTAR (ödemeler altbilgisinden)
                    r4 = r3 + 1
                    worksheet.merge_range(r4, 0, r4, 3, "ÖDENEN TUTAR", label_right_fmt)
                    pay_footer_excel = total_row + 1
                    formula_paid = f'=SUM(E{start_r}:E{end_r})'
                    worksheet.write_formula(r4, 4, formula_paid, money_fmt)
                    # 6) KALAN TUTAR = r3 - r4
                    r5 = r4 + 1
                    worksheet.merge_range(r5, 0, r5, 3, "KALAN TUTAR", label_right_fmt)
                    r3e = r3 + 1
                    r4e = r4 + 1
                    formula_remaining = f'=E{r3e}-E{r4e}'
                    worksheet.write_formula(r5, 4, formula_remaining, money_fmt)
                    r5e = r5 + 1
                    summary_meta.append((sheet, rHe, rHYe, r1e, r2e, r3e, r4e, r5e))
                # Footer totals and unique date count for yevmiye table in a single merged row (A:E)
                n = len(df)
                footer_row = yev_start + n
                if n > 0:
                    # Data rows are written starting at yev_start (0-based)
                    data_start_excel = yev_start + 1  # convert to 1-based
                    data_end_excel = yev_start + n
                    formula = (
                        f'="Toplam Yevmiye Sayısı: " & ('
                        f'SUMPRODUCT(1/COUNTIF(B{data_start_excel}:B{data_end_excel},B{data_start_excel}:B{data_end_excel})))'
                    )
                    worksheet.merge_range(footer_row, 0, footer_row, 4, formula, title_center_fmt)
                else:
                    worksheet.merge_range(footer_row, 0, footer_row, 4, f"Toplam Yevmiye Sayısı: 0", title_center_fmt)

                # If no payments, still add Analysis table below yevmiye footer with paid=0
                if pay_df.empty:
                    ana_title_row = (yev_start + n) + 2
                    worksheet.merge_range(ana_title_row, 0, ana_title_row, 4, "Analiz", title_dark_fmt)
                    yev_footer_excel = (yev_start + n) + 1
                    # 0) HARİCİ İŞLER TOPLAM TUTAR
                    rH = ana_title_row + 1
                    worksheet.merge_range(rH, 0, rH, 3, "HARİCİ İŞLER TOPLAM TUTAR", label_right_fmt)
                    if har_sum_start is not None and har_sum_end is not None:
                        formula_hsum = f'=SUM(H{har_sum_start}:H{har_sum_end})'
                        worksheet.write_formula(rH, 4, formula_hsum, money_fmt)
                    else:
                        worksheet.write_number(rH, 4, 0.0, money_fmt)
                    # 1) HARİCİ YEVMİYE TOPLAM
                    rHY = rH + 1
                    worksheet.merge_range(rHY, 0, rHY, 3, "HARİCİ YEVMİYE TOPLAM", label_right_fmt)
                    if hy_sum_start is not None and hy_sum_end is not None:
                        formula_hy_sum = f'=SUM(B{hy_sum_start}:B{hy_sum_end})'
                        worksheet.write_formula(rHY, 4, formula_hy_sum, cell_fmt)
                    else:
                        worksheet.write_number(rHY, 4, 0.0, cell_fmt)

                    # 2) TOPLAM YEVMİYE SAYISI
                    r1 = rHY + 1
                    worksheet.merge_range(r1, 0, r1, 3, "TOPLAM YEVMİYE SAYISI", label_right_fmt)
                    rHYe = rHY + 1
                    formula_yev_count = f'=VALUE(SUBSTITUTE(A{yev_footer_excel},"Toplam Yevmiye Sayısı: ",""))+E{rHYe}'
                    worksheet.write_formula(r1, 4, formula_yev_count, cell_fmt)
                    # 2) YEVMİYE FİYATI (calisanlar.yevmiye_fiyati)
                    r2 = r1 + 1
                    worksheet.merge_range(r2, 0, r2, 3, "YEVMİYE FİYATI", label_right_fmt)
                    if worker_price is not None:
                        try:
                            worksheet.write_number(r2, 4, float(worker_price), money_fmt)
                        except Exception:
                            worksheet.write_blank(r2, 4, None, money_fmt)
                    else:
                        worksheet.write_blank(r2, 4, None, money_fmt)
                    # 3) TOPLAM TUTAR
                    r3 = r2 + 1
                    worksheet.merge_range(r3, 0, r3, 3, "TOPLAM TUTAR", label_right_fmt)
                    rHe = rH + 1
                    r1e = r1 + 1
                    r2e = r2 + 1
                    formula_total = f'=E{r1e}*E{r2e}+E{rHe}'
                    worksheet.write_formula(r3, 4, formula_total, money_fmt)
                    # 4) ÖDENEN TUTAR = 0
                    r4 = r3 + 1
                    worksheet.merge_range(r4, 0, r4, 3, "ÖDENEN TUTAR", label_right_fmt)
                    worksheet.write_number(r4, 4, 0.0, money_fmt)
                    # 5) KALAN TUTAR
                    r5 = r4 + 1
                    worksheet.merge_range(r5, 0, r5, 3, "KALAN TUTAR", label_right_fmt)
                    r3e = r3 + 1
                    r4e = r4 + 1
                    formula_remaining = f'=E{r3e}-E{r4e}'
                    worksheet.write_formula(r5, 4, formula_remaining, money_fmt)
                    r5e = r5 + 1
                    summary_meta.append((sheet, rHe, rHYe, r1e, r2e, r3e, r4e, r5e))
            # Summary sheet (Özet) referencing Analiz tabloları
            try:
                if summary_meta:
                    logger.info("Preparing summary sheet; workers=%d", len(summary_meta))
                    sum_sheet = _sanitize_sheet_name("Özet", used_sheets)
                    workbook = writer.book
                    ws = workbook.add_worksheet(sum_sheet)
                    header_fmt = workbook.add_format({"bold": True, "bg_color": "#E0E0E0", "border": 1})
                    money_fmt_s = workbook.add_format({"num_format": "[$₺-41F]#,##0.00;-[$₺-41F]#,##0.00", "border": 1})
                    cell_fmt_s = workbook.add_format({"border": 1})
                    title_center_fmt_s = workbook.add_format({"bold": True, "align": "center", "valign": "vcenter", "border": 1})
                    ws.merge_range(0, 0, 0, 6, "Özet", title_center_fmt_s)
                    headers = [
                        "Çalışan",
                        "Harici İşler Toplam Tutar",
                        "Toplam Yevmiye",
                        "Yevmiye Fiyatı",
                        "Toplam Tutar",
                        "Ödenen Tutar",
                        "Kalan Tutar",
                    ]
                    for i, h in enumerate(headers):
                        ws.write(1, i, h, header_fmt)
                    widths = [28, 18, 18, 18, 18, 18, 18]
                    for i, wdt in enumerate(widths):
                        ws.set_column(i, i, wdt)
                    for idx, meta in enumerate(summary_meta):
                        row = 2 + idx
                        sh, rHe, _rHYe, r1e, r2e, r3e, r4e, r5e = meta
                        sh_quoted = sh.replace("'", "''")
                        ws.write_formula(row, 0, "='" + sh_quoted + "'!A1", cell_fmt_s)
                        ws.write_formula(row, 1, "='" + sh_quoted + f"'!E{rHe}", money_fmt_s)
                        ws.write_formula(row, 2, "='" + sh_quoted + f"'!E{r1e}", cell_fmt_s)
                        ws.write_formula(row, 3, "='" + sh_quoted + f"'!E{r2e}", money_fmt_s)
                        ws.write_formula(row, 4, "='" + sh_quoted + f"'!E{r3e}", money_fmt_s)
                        ws.write_formula(row, 5, "='" + sh_quoted + f"'!E{r4e}", money_fmt_s)
                        ws.write_formula(row, 6, "='" + sh_quoted + f"'!E{r5e}", money_fmt_s)
                    nsum = len(summary_meta)
                    total_row = 2 + nsum
                    ws.write(total_row, 0, "Toplam", title_center_fmt_s)
                    ws.write_formula(total_row, 1, f"=SUM(B3:B{2+nsum})", money_fmt_s)
                    ws.write_formula(total_row, 2, f"=SUM(C3:C{2+nsum})", cell_fmt_s)
                    ws.write_blank(total_row, 3, None, money_fmt_s)
                    ws.write_formula(total_row, 4, f"=SUM(E3:E{2+nsum})", money_fmt_s)
                    ws.write_formula(total_row, 5, f"=SUM(F3:F{2+nsum})", money_fmt_s)
                    ws.write_formula(total_row, 6, f"=SUM(G3:G{2+nsum})", money_fmt_s)
            except Exception:
                pass

            logger.info("Export completed successfully: %s", out_xlsx)
            if not wrote_any_sheet:
                raise SystemExit("Filtreye uygun veri bulunamadı.")
            return out_xlsx
    finally:
        conn.close()


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(description="SQLite'ten yevmiye raporunu Excel'e aktar")
    parser.add_argument("--db", default="yevmiye.db", help="SQLite veritabanı dosyası")
    parser.add_argument("--table", default="yevmiye", help="Tablo adı")
    parser.add_argument("--payments-table", default="odemeler", help="Ödemeler tablo adı")
    parser.add_argument("--out", default="YevmiyecilerExport.xlsx", help="Çıktı Excel dosyası")
    args = parser.parse_args(argv)

    db_path = os.path.abspath(args.db)
    out_path = os.path.abspath(args.out)

    if not os.path.exists(db_path):
        print(f"Veritabanı bulunamadı: {db_path}")
        return 1

    path = export_excel(db_path, args.table, out_path, args.payments_table)
    print(f"Rapor oluşturuldu: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
