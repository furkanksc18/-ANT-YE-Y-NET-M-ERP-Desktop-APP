from __future__ import annotations

import json
import os
from typing import Any

from app.qt.appearance.models import AppearanceState, ThemeSet


def get_appearance_config_path() -> str:
    home = os.path.expanduser("~")
    return os.path.join(home, ".config", "kayit-app", "appearance.json")


def get_core_sets() -> list[ThemeSet]:
    return [
        ThemeSet(
            id="core_modern_light",
            name="Modern Açık",
            is_core=True,
            settings={
                "theme": "light",
                "font_scale": 1.0,
                "density": "normal",
                "accent_color": "#0078D4",
                "corner_radius": 8,
            },
        ),
        ThemeSet(
            id="core_modern_dark",
            name="Modern Koyu",
            is_core=True,
            settings={
                "theme": "dark",
                "font_scale": 1.0,
                "density": "normal",
                "accent_color": "#60CDFF",
                "corner_radius": 8,
            },
        ),
    ]


class AppearanceStore:
    def __init__(self, path: str | None = None):
        self.path = path or get_appearance_config_path()

    def load(self) -> AppearanceState:
        core_sets = get_core_sets()
        default_core_id = core_sets[0].id if core_sets else ""
        missing_file = False

        try:
            with open(self.path, "r", encoding="utf-8") as f:
                raw = json.load(f)
        except FileNotFoundError:
            raw = {}
            missing_file = True
        except Exception:
            raw = {}

        state = AppearanceState.from_dict(raw if isinstance(raw, dict) else {})

        active = state.active_set_id or ""
        default = state.default_set_id or ""

        all_ids = {s.id for s in core_sets}
        all_ids.update({s.id for s in state.user_sets})

        if default not in all_ids:
            default = default_core_id
        if active not in all_ids:
            active = default

        favs = [fid for fid in (state.favorite_set_ids or []) if fid in all_ids]
        out = AppearanceState(
            active_set_id=active,
            default_set_id=default,
            favorite_set_ids=favs,
            user_sets=state.user_sets,
        )
        if missing_file:
            try:
                self.save(out)
            except Exception:
                pass
        return out

    def save(self, state: AppearanceState) -> None:
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        payload: dict[str, Any] = state.to_dict()
        payload.pop("core_sets", None)
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)


def resolve_set(state: AppearanceState, set_id: str) -> ThemeSet | None:
    for s in get_core_sets():
        if s.id == set_id:
            return s
    for s in state.user_sets or []:
        if s.id == set_id:
            return s
    return None
