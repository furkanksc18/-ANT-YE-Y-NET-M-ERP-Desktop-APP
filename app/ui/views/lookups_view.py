from __future__ import annotations

from dataclasses import dataclass
from typing import Callable


@dataclass
class LookupsView:
    set_calisanlar: Callable[[list[str]], None]
    set_santiyeler: Callable[[list[str]], None]
