from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


@dataclass
class HariciIsSaveView:
    get_calisan: Callable[[], str]
    get_santiye: Callable[[], str]
    get_is_kalemi: Callable[[], str]
    get_aciklama: Callable[[], str]
    get_birim: Callable[[], str]
    get_metraj_txt: Callable[[], str]
    get_birim_fiyati_txt: Callable[[], str]

    clear_form: Callable[[], None]
    toast: Callable[[str], None]

    refresh_kayitlar: Callable[[], None]

    ask_yes_no: Callable[[str, str], bool]
    show_warning: Callable[[str, str], None]
    show_error: Callable[[str, str], None]
