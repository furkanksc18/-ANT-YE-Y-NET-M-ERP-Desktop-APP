from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


@dataclass
class ExportExcelDialogView:
    ask_save_path: Callable[[str, str], str]

    set_busy: Callable[[bool], None]
    run_bg: Callable[[Callable[[], object], Callable[[object], None], Callable[[Exception], None]], None]

    show_info: Callable[[str, str], None]
    show_error: Callable[[str, str], None]
