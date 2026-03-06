from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


@dataclass
class HariciYevmiyeSaveView:
    get_calisan: Callable[[], str]
    get_sayi_txt: Callable[[], str]

    clear_form: Callable[[], None]
    toast: Callable[[str], None]

    refresh_kayitlar: Callable[[], None]

    show_warning: Callable[[str, str], None]
    show_error: Callable[[str, str], None]
