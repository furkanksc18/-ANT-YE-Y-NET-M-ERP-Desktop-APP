import csv

from app.utils import parse_yevmiye_lines
from app.context import AppContext
from app.ui.views.bulk_import_view import BulkImportView
from app.use_cases import yevmiye_use_cases


def read_csv_as_lines(path: str) -> str:
    with open(path, "r", newline="", encoding="utf-8") as f:
        sniffer = csv.Sniffer()
        sample = f.read(2048)
        f.seek(0)
        try:
            dialect = sniffer.sniff(sample)
        except csv.Error:
            dialect = csv.excel
        reader = csv.reader(f, dialect)
        lines: list[str] = []
        for row in reader:
            if not row:
                continue
            lines.append(",".join(row))
        return "\n".join(lines)


def _make_view(owner) -> BulkImportView:
    return BulkImportView(
        run_bg=lambda work, ok: owner._run_bg(work, on_success=ok),
        refresh_lookups=lambda: owner._load_lookups(),
        refresh_kayitlar=lambda: owner._kayitlar_refresh(),
        toast=lambda msg: owner._toast(msg),
        toast_in=lambda parent, msg: owner._toast_in(parent, msg),
    )


def start_import_v2(context: AppContext, view: BulkImportView, data: str, parent=None):
    items = parse_yevmiye_lines(data)

    def work():
        return yevmiye_use_cases.bulk_add_yevmiye(context, items)

    def ok(n):
        try:
            view.refresh_lookups()
        except Exception:
            pass
        try:
            view.refresh_kayitlar()
        except Exception:
            pass
        try:
            if parent is not None:
                view.toast_in(parent, f"{n} satır eklendi")
            else:
                view.toast(f"{n} satır eklendi")
        except Exception:
            pass

    view.run_bg(work, ok)


def start_import(owner, data: str, parent=None):
    return start_import_v2(owner.context, _make_view(owner), data, parent=parent)
