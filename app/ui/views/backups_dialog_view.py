from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Any


@dataclass
class BackupsDialogView:
    get_parent: Callable[[], Any]

    list_backups: Callable[[], list[dict]]
    restore_backup: Callable[[str], None]

    ask_yes_no: Callable[[str, str], bool]
    show_warning: Callable[[str, str], None]
    show_error: Callable[[str, str], None]
