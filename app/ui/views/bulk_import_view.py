from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


@dataclass
class BulkImportView:
    run_bg: Callable[[Callable[[], object], Callable[[object], None]], None]

    refresh_lookups: Callable[[], None]
    refresh_kayitlar: Callable[[], None]

    toast: Callable[[str], None]
    toast_in: Callable[[object, str], None]
