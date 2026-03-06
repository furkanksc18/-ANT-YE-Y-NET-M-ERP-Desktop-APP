from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Any


@dataclass
class CalisanDialogsView:
    get_parent: Callable[[], Any]

    get_selected_calisan_id: Callable[[], int | None]

    refresh_lookups: Callable[[], None]
    refresh_calisanlar: Callable[[], None]

    show_warning: Callable[[str, str], None]
    show_error: Callable[[str, str], None]
