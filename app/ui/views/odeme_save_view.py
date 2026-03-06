from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


@dataclass
class OdemeSaveView:
    get_tarih: Callable[[], str]
    get_calisan: Callable[[], str]
    get_tur: Callable[[], str]
    get_aciklama: Callable[[], str]
    get_tutar_txt: Callable[[], str]

    clear_form: Callable[[], None]
    toast: Callable[[str], None]

    refresh_lookups: Callable[[], None]
    refresh_kayitlar: Callable[[], None]

    ask_yes_no: Callable[[str, str], bool]
    show_warning: Callable[[str, str], None]
    show_error: Callable[[str, str], None]
