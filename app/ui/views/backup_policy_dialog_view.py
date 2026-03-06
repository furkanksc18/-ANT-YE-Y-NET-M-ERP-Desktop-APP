from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Any


@dataclass
class BackupPolicyDialogView:
    get_parent: Callable[[], Any]

    toast: Callable[[str], None]
    show_warning: Callable[[str, str], None]
