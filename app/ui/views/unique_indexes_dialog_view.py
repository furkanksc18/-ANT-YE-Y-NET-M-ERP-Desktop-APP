from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Any


@dataclass
class UniqueIndexesDialogView:
    get_parent: Callable[[], Any]

    ask_yes_no: Callable[[str, str], bool]
    show_error: Callable[[str, str], None]

    run_bg: Callable[[Callable[[], None], Callable[[object], None] | None], None]
    toast: Callable[[str], None]
