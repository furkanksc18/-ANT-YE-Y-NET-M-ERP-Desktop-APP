from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Any


@dataclass
class KayitEditDialogsView:
    get_parent: Callable[[], Any]

    get_calisan_values_yevmiye: Callable[[], list[str]]
    get_santiye_values_yevmiye: Callable[[], list[str]]

    get_calisan_values_harici_yevmiye: Callable[[], list[str]]

    get_calisan_values_odeme: Callable[[], list[str]]

    get_calisan_values_harici_is: Callable[[], list[str]]
    get_santiye_values_harici_is: Callable[[], list[str]]

    refresh_lookups: Callable[[], None]
    refresh_kayitlar: Callable[[], None]

    show_warning: Callable[[str, str], None]
    show_error: Callable[[str, str], None]

    set_active_modal: Callable[[Any], None]
