from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ThemeSet:
    id: str
    name: str
    is_core: bool
    settings: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "is_core": bool(self.is_core),
            "settings": dict(self.settings or {}),
        }

    @staticmethod
    def from_dict(d: dict[str, Any]) -> "ThemeSet":
        return ThemeSet(
            id=str(d.get("id") or ""),
            name=str(d.get("name") or ""),
            is_core=bool(d.get("is_core", False)),
            settings=dict(d.get("settings") or {}),
        )


@dataclass(frozen=True)
class AppearanceState:
    active_set_id: str
    default_set_id: str
    favorite_set_ids: list[str]
    user_sets: list[ThemeSet]

    def to_dict(self) -> dict[str, Any]:
        return {
            "active_set_id": self.active_set_id,
            "default_set_id": self.default_set_id,
            "favorite_set_ids": list(self.favorite_set_ids or []),
            "user_sets": [s.to_dict() for s in (self.user_sets or [])],
        }

    @staticmethod
    def from_dict(d: dict[str, Any]) -> "AppearanceState":
        raw_sets = d.get("user_sets") or []
        user_sets: list[ThemeSet] = []
        if isinstance(raw_sets, list):
            for it in raw_sets:
                if isinstance(it, dict):
                    user_sets.append(ThemeSet.from_dict(it))

        raw_favs = d.get("favorite_set_ids") or []
        favs: list[str] = []
        if isinstance(raw_favs, list):
            for it in raw_favs:
                if it is None:
                    continue
                favs.append(str(it))
        return AppearanceState(
            active_set_id=str(d.get("active_set_id") or ""),
            default_set_id=str(d.get("default_set_id") or ""),
            favorite_set_ids=favs,
            user_sets=user_sets,
        )
