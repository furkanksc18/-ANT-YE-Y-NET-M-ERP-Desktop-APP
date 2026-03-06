from __future__ import annotations

import uuid
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QDialog,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QGroupBox,
    QFormLayout,
    QLineEdit,
    QComboBox,
    QDoubleSpinBox,
    QSpinBox,
    QPushButton,
    QColorDialog,
    QDialogButtonBox,
    QMessageBox,
)

from app.qt.appearance.apply import apply_theme_settings
from app.qt.appearance.models import AppearanceState, ThemeSet
from app.qt.appearance.store import AppearanceStore, get_core_sets, resolve_set


def _all_sets(state: AppearanceState) -> list[ThemeSet]:
    return list(get_core_sets()) + list(state.user_sets or [])


def _is_favorite(state: AppearanceState, set_id: str) -> bool:
    return bool(set_id) and set_id in set(state.favorite_set_ids or [])


def _find_user_set_index(state: AppearanceState, set_id: str) -> int | None:
    for i, s in enumerate(state.user_sets or []):
        if s.id == set_id:
            return i
    return None


def _get_core_baseline_for_set(s: ThemeSet | None) -> ThemeSet:
    core_sets = get_core_sets()
    if not core_sets:
        return ThemeSet(id="core_empty", name="Core", is_core=True, settings={})
    if s is None:
        return core_sets[0]
    theme = str((s.settings or {}).get("theme") or "").lower()
    if theme:
        for cs in core_sets:
            if str((cs.settings or {}).get("theme") or "").lower() == theme:
                return cs
    return core_sets[0]


class AppearanceSettingsDialog(QDialog):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setWindowTitle("Görüntü Ayarları")
        self.resize(820, 520)

        self.store = AppearanceStore()
        self.state = self.store.load()

        self._building = False
        self._current_set_id: str | None = None

        root = QHBoxLayout(self)

        self.list_sets = QListWidget()
        self.list_sets.setMinimumWidth(240)
        self.list_sets.currentItemChanged.connect(self._on_set_selected)
        root.addWidget(self.list_sets, 0)

        right = QVBoxLayout()
        root.addLayout(right, 1)

        btn_row = QHBoxLayout()
        right.addLayout(btn_row)

        self.btn_apply = QPushButton("Uygula")
        self.btn_apply.clicked.connect(self._apply_selected)
        btn_row.addWidget(self.btn_apply)

        self.btn_default = QPushButton("Varsayılan Yap")
        self.btn_default.clicked.connect(self._set_default)
        btn_row.addWidget(self.btn_default)

        self.btn_duplicate = QPushButton("Kopyala")
        self.btn_duplicate.clicked.connect(self._duplicate_selected)
        btn_row.addWidget(self.btn_duplicate)

        self.btn_favorite = QPushButton("Favori")
        self.btn_favorite.clicked.connect(self._toggle_favorite)
        btn_row.addWidget(self.btn_favorite)

        self.btn_delete = QPushButton("Sil")
        self.btn_delete.clicked.connect(self._delete_selected)
        btn_row.addWidget(self.btn_delete)

        btn_row.addStretch(1)

        gb = QGroupBox("Ayarlar")
        right.addWidget(gb, 1)
        form = QFormLayout(gb)

        self.edit_name = QLineEdit()
        self.edit_name.textEdited.connect(self._on_name_changed)
        form.addRow("Set Adı", self.edit_name)

        self.cmb_theme = QComboBox()
        self.cmb_theme.addItem("Açık", "light")
        self.cmb_theme.addItem("Koyu", "dark")
        self.cmb_theme.currentIndexChanged.connect(self._on_field_changed)
        form.addRow("Tema", self.cmb_theme)

        self.spin_font = QDoubleSpinBox()
        self.spin_font.setRange(0.7, 1.8)
        self.spin_font.setSingleStep(0.05)
        self.spin_font.valueChanged.connect(self._on_field_changed)
        form.addRow("Yazı Boyutu Ölçeği", self.spin_font)

        self.cmb_density = QComboBox()
        self.cmb_density.addItem("Sıkı", "tight")
        self.cmb_density.addItem("Normal", "normal")
        self.cmb_density.addItem("Rahat", "comfortable")
        self.cmb_density.currentIndexChanged.connect(self._on_field_changed)
        form.addRow("Yoğunluk", self.cmb_density)

        accent_row = QHBoxLayout()
        self.btn_accent = QPushButton("Renk Seç")
        self.btn_accent.clicked.connect(self._pick_accent)
        accent_row.addWidget(self.btn_accent)
        self.btn_reset_theme_block = QPushButton("Tema Reset")
        self.btn_reset_theme_block.clicked.connect(self._reset_theme_block)
        accent_row.addWidget(self.btn_reset_theme_block)
        accent_row.addStretch(1)
        form.addRow("Accent", accent_row)

        radius_row = QHBoxLayout()
        self.spin_radius = QSpinBox()
        self.spin_radius.setRange(0, 18)
        self.spin_radius.setSingleStep(1)
        self.spin_radius.valueChanged.connect(self._on_field_changed)
        radius_row.addWidget(self.spin_radius)
        self.btn_reset_radius_block = QPushButton("Radius Reset")
        self.btn_reset_radius_block.clicked.connect(self._reset_radius_block)
        radius_row.addWidget(self.btn_reset_radius_block)
        radius_row.addStretch(1)
        form.addRow("Corner Radius", radius_row)

        bottom = QHBoxLayout()
        right.addLayout(bottom)

        self.btn_reset_set = QPushButton("Set Reset")
        self.btn_reset_set.clicked.connect(self._reset_set)
        bottom.addWidget(self.btn_reset_set)

        self.lbl_state = QLabel("")
        self.lbl_state.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        bottom.addWidget(self.lbl_state)
        bottom.addStretch(1)

        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self.buttons.rejected.connect(self.reject)
        bottom.addWidget(self.buttons)

        self._rebuild_set_list(select_id=self.state.active_set_id)

    def closeEvent(self, event) -> None:
        try:
            ts = resolve_set(self.state, str(self.state.active_set_id or ""))
            if ts is not None:
                apply_theme_settings(dict(ts.settings or {}))
        except Exception:
            pass
        try:
            event.accept()
        except Exception:
            pass

    def reject(self) -> None:
        try:
            ts = resolve_set(self.state, str(self.state.active_set_id or ""))
            if ts is not None:
                apply_theme_settings(dict(ts.settings or {}))
        except Exception:
            pass
        super().reject()

    def _rebuild_set_list(self, select_id: str | None = None) -> None:
        self._building = True
        try:
            self.list_sets.clear()

            sets = list(_all_sets(self.state))
            favs = set(self.state.favorite_set_ids or [])
            sets.sort(key=lambda x: (0 if x.id in favs else 1, 0 if x.is_core else 1, x.name.lower()))

            for s in sets:
                label = s.name
                if s.is_core:
                    label = f"{label}"
                if s.id in favs:
                    label = f"{label} (Favori)"
                if s.id == self.state.default_set_id:
                    label = f"{label} (Varsayılan)"
                if s.id == self.state.active_set_id:
                    label = f"{label} (Aktif)"
                it = QListWidgetItem(label)
                it.setData(Qt.ItemDataRole.UserRole, s.id)
                self.list_sets.addItem(it)

            if select_id:
                for i in range(self.list_sets.count()):
                    it = self.list_sets.item(i)
                    if it.data(Qt.ItemDataRole.UserRole) == select_id:
                        self.list_sets.setCurrentRow(i)
                        break
        finally:
            self._building = False

    def _get_selected_id(self) -> str | None:
        it = self.list_sets.currentItem()
        if it is None:
            return None
        try:
            return str(it.data(Qt.ItemDataRole.UserRole) or "")
        except Exception:
            return None

    def _get_selected_set(self) -> ThemeSet | None:
        sid = self._get_selected_id()
        if not sid:
            return None
        return resolve_set(self.state, sid)

    def _on_set_selected(self, _cur: QListWidgetItem | None, _prev: QListWidgetItem | None) -> None:
        if self._building:
            return
        s = self._get_selected_set()
        self._current_set_id = s.id if s else None
        self._load_fields(s)
        try:
            if s is not None:
                apply_theme_settings(dict(s.settings or {}))
        except Exception:
            pass

    def _load_fields(self, s: ThemeSet | None) -> None:
        self._building = True
        try:
            if s is None:
                return
            st = dict(s.settings or {})
            self.edit_name.setText(str(s.name or ""))
            self._set_combo_data(self.cmb_theme, str(st.get("theme") or "light").lower())
            try:
                self.spin_font.setValue(float(st.get("font_scale") or 1.0))
            except Exception:
                self.spin_font.setValue(1.0)
            self._set_combo_data(self.cmb_density, str(st.get("density") or "normal").lower())
            try:
                self.spin_radius.setValue(int(st.get("corner_radius") or 0))
            except Exception:
                self.spin_radius.setValue(0)
        finally:
            self._building = False

        self._update_buttons(s)
        self._update_state_label(s)

    def _update_state_label(self, s: ThemeSet | None) -> None:
        try:
            sel = s.name if s else "-"
        except Exception:
            sel = "-"
        try:
            active = resolve_set(self.state, self.state.active_set_id)
            active_name = active.name if active else "-"
        except Exception:
            active_name = "-"
        try:
            default = resolve_set(self.state, self.state.default_set_id)
            default_name = default.name if default else "-"
        except Exception:
            default_name = "-"

        preview = ""
        try:
            if s is not None and str(s.id or "") and str(s.id) != str(self.state.active_set_id or ""):
                preview = " | Önizleme"
        except Exception:
            preview = ""

        self.lbl_state.setText(f"Seçili: {sel} | Aktif: {active_name} | Varsayılan: {default_name}{preview}")

    def _update_buttons(self, s: ThemeSet | None) -> None:
        is_core = bool(s.is_core) if s else True
        self.btn_delete.setEnabled(not is_core)
        self.btn_duplicate.setEnabled(s is not None)
        self.btn_default.setEnabled(s is not None)
        can_apply = False
        try:
            can_apply = s is not None and str(s.id or "") and str(s.id) != str(self.state.active_set_id or "")
        except Exception:
            can_apply = False
        self.btn_apply.setEnabled(bool(can_apply))
        self.btn_favorite.setEnabled(s is not None)
        self.btn_reset_set.setEnabled(s is not None and not is_core)
        self.btn_reset_theme_block.setEnabled(s is not None and not is_core)
        self.btn_reset_radius_block.setEnabled(s is not None and not is_core)

        if can_apply:
            self.btn_apply.setText("Aktif Et")
        else:
            self.btn_apply.setText("Aktif")

        if s is not None and _is_favorite(self.state, s.id):
            self.btn_favorite.setText("Favoriden Çıkar")
        else:
            self.btn_favorite.setText("Favori Yap")

    def _set_combo_data(self, cmb: QComboBox, data: str) -> None:
        for i in range(cmb.count()):
            if str(cmb.itemData(i)) == data:
                cmb.setCurrentIndex(i)
                return
        cmb.setCurrentIndex(0)

    def _on_field_changed(self, *_args) -> None:
        if self._building:
            return
        self._commit_fields_to_selected(create_copy_if_core=True)

    def _on_name_changed(self, _text: str) -> None:
        if self._building:
            return
        self._commit_name_to_selected(create_copy_if_core=True)

    def _commit_name_to_selected(self, create_copy_if_core: bool) -> None:
        s = self._get_selected_set()
        if s is None:
            return

        if s.is_core and create_copy_if_core:
            s = self._duplicate_set(s, select_new=True)
            if s is None:
                return

        idx = _find_user_set_index(self.state, s.id)
        if idx is None:
            return

        name = str(self.edit_name.text() or "").strip()
        if not name:
            name = "Tema"

        updated = ThemeSet(id=s.id, name=name, is_core=False, settings=dict(s.settings or {}))
        user_sets = list(self.state.user_sets or [])
        user_sets[idx] = updated
        self.state = AppearanceState(
            active_set_id=self.state.active_set_id,
            default_set_id=self.state.default_set_id,
            favorite_set_ids=self.state.favorite_set_ids,
            user_sets=user_sets,
        )
        self._save_state()
        self._rebuild_set_list(select_id=updated.id)

    def _commit_fields_to_selected(self, create_copy_if_core: bool) -> None:
        s = self._get_selected_set()
        if s is None:
            return

        if s.is_core and create_copy_if_core:
            s = self._duplicate_set(s, select_new=True)
            if s is None:
                return

        idx = _find_user_set_index(self.state, s.id)
        if idx is None:
            return

        settings: dict[str, Any] = dict(s.settings or {})
        settings["theme"] = str(self.cmb_theme.currentData() or "light")
        settings["font_scale"] = float(self.spin_font.value())
        settings["density"] = str(self.cmb_density.currentData() or "normal")
        settings["corner_radius"] = int(self.spin_radius.value())

        updated = ThemeSet(id=s.id, name=s.name, is_core=False, settings=settings)
        user_sets = list(self.state.user_sets or [])
        user_sets[idx] = updated
        self.state = AppearanceState(
            active_set_id=self.state.active_set_id,
            default_set_id=self.state.default_set_id,
            favorite_set_ids=self.state.favorite_set_ids,
            user_sets=user_sets,
        )
        self._save_state()
        apply_theme_settings(updated.settings)
        self._rebuild_set_list(select_id=updated.id)

    def _pick_accent(self) -> None:
        s = self._get_selected_set()
        if s is None:
            return
        if s.is_core:
            s = self._duplicate_set(s, select_new=True)
            if s is None:
                return

        idx = _find_user_set_index(self.state, s.id)
        if idx is None:
            return

        cur = QColor(str((s.settings or {}).get("accent_color") or "#0078D4"))
        color = QColorDialog.getColor(cur, self, "Accent Rengi Seç")
        if not color.isValid():
            return

        settings: dict[str, Any] = dict(s.settings or {})
        settings["accent_color"] = str(color.name())
        updated = ThemeSet(id=s.id, name=s.name, is_core=False, settings=settings)

        user_sets = list(self.state.user_sets or [])
        user_sets[idx] = updated
        self.state = AppearanceState(
            active_set_id=self.state.active_set_id,
            default_set_id=self.state.default_set_id,
            favorite_set_ids=self.state.favorite_set_ids,
            user_sets=user_sets,
        )
        self._save_state()
        apply_theme_settings(updated.settings)
        self._rebuild_set_list(select_id=updated.id)

    def _duplicate_set(self, src: ThemeSet, select_new: bool) -> ThemeSet | None:
        new_id = f"user_{uuid.uuid4().hex[:10]}"
        base_name = src.name.strip() or "Tema"
        new_name = f"{base_name} Kopya"
        ns = ThemeSet(id=new_id, name=new_name, is_core=False, settings=dict(src.settings or {}))
        user_sets = list(self.state.user_sets or [])
        user_sets.append(ns)
        self.state = AppearanceState(
            active_set_id=self.state.active_set_id,
            default_set_id=self.state.default_set_id,
            favorite_set_ids=self.state.favorite_set_ids,
            user_sets=user_sets,
        )
        self._save_state()
        if select_new:
            self._rebuild_set_list(select_id=ns.id)
        return ns

    def _apply_selected(self) -> None:
        s = self._get_selected_set()
        if s is None:
            return
        self.state = AppearanceState(
            active_set_id=s.id,
            default_set_id=self.state.default_set_id,
            favorite_set_ids=self.state.favorite_set_ids,
            user_sets=self.state.user_sets,
        )
        self._save_state()
        apply_theme_settings(dict(s.settings or {}))
        self._rebuild_set_list(select_id=s.id)
        self._update_state_label(s)

    def _set_default(self) -> None:
        s = self._get_selected_set()
        if s is None:
            return
        self.state = AppearanceState(
            active_set_id=self.state.active_set_id,
            default_set_id=s.id,
            favorite_set_ids=self.state.favorite_set_ids,
            user_sets=self.state.user_sets,
        )
        self._save_state()
        self._rebuild_set_list(select_id=s.id)
        self._update_state_label(s)

    def _duplicate_selected(self) -> None:
        s = self._get_selected_set()
        if s is None:
            return
        self._duplicate_set(s, select_new=True)

    def _delete_selected(self) -> None:
        s = self._get_selected_set()
        if s is None:
            return
        if s.is_core:
            return

        if QMessageBox.question(self, "Onay", "Seçili set silinsin mi?") != QMessageBox.StandardButton.Yes:
            return

        idx = _find_user_set_index(self.state, s.id)
        if idx is None:
            return

        user_sets = list(self.state.user_sets or [])
        user_sets.pop(idx)

        active = self.state.active_set_id
        default = self.state.default_set_id
        if active == s.id:
            active = default
        if default == s.id:
            default = get_core_sets()[0].id

        favs = [fid for fid in (self.state.favorite_set_ids or []) if fid != s.id]

        self.state = AppearanceState(active_set_id=active, default_set_id=default, favorite_set_ids=favs, user_sets=user_sets)
        self._save_state()
        self._rebuild_set_list(select_id=active)

    def _toggle_favorite(self) -> None:
        s = self._get_selected_set()
        if s is None:
            return
        sid = s.id
        favs = list(self.state.favorite_set_ids or [])
        if sid in favs:
            favs = [x for x in favs if x != sid]
        else:
            favs.append(sid)
        self.state = AppearanceState(
            active_set_id=self.state.active_set_id,
            default_set_id=self.state.default_set_id,
            favorite_set_ids=favs,
            user_sets=self.state.user_sets,
        )
        self._save_state()
        self._rebuild_set_list(select_id=sid)

    def _reset_set(self) -> None:
        s = self._get_selected_set()
        if s is None or s.is_core:
            return
        idx = _find_user_set_index(self.state, s.id)
        if idx is None:
            return

        core = _get_core_baseline_for_set(s)
        updated = ThemeSet(id=s.id, name=s.name, is_core=False, settings=dict(core.settings or {}))
        user_sets = list(self.state.user_sets or [])
        user_sets[idx] = updated
        self.state = AppearanceState(
            active_set_id=self.state.active_set_id,
            default_set_id=self.state.default_set_id,
            favorite_set_ids=self.state.favorite_set_ids,
            user_sets=user_sets,
        )
        self._save_state()
        apply_theme_settings(updated.settings)
        self._rebuild_set_list(select_id=updated.id)

    def _reset_theme_block(self) -> None:
        s = self._get_selected_set()
        if s is None or s.is_core:
            return
        idx = _find_user_set_index(self.state, s.id)
        if idx is None:
            return

        core = _get_core_baseline_for_set(s)
        settings = dict(s.settings or {})
        for k in ("theme", "accent_color"):
            if k in core.settings:
                settings[k] = core.settings[k]
        updated = ThemeSet(id=s.id, name=s.name, is_core=False, settings=settings)
        user_sets = list(self.state.user_sets or [])
        user_sets[idx] = updated
        self.state = AppearanceState(
            active_set_id=self.state.active_set_id,
            default_set_id=self.state.default_set_id,
            favorite_set_ids=self.state.favorite_set_ids,
            user_sets=user_sets,
        )
        self._save_state()
        apply_theme_settings(updated.settings)
        self._rebuild_set_list(select_id=updated.id)

    def _reset_radius_block(self) -> None:
        s = self._get_selected_set()
        if s is None or s.is_core:
            return
        idx = _find_user_set_index(self.state, s.id)
        if idx is None:
            return

        core = _get_core_baseline_for_set(s)
        settings = dict(s.settings or {})
        if "corner_radius" in core.settings:
            settings["corner_radius"] = core.settings["corner_radius"]
        updated = ThemeSet(id=s.id, name=s.name, is_core=False, settings=settings)
        user_sets = list(self.state.user_sets or [])
        user_sets[idx] = updated
        self.state = AppearanceState(
            active_set_id=self.state.active_set_id,
            default_set_id=self.state.default_set_id,
            favorite_set_ids=self.state.favorite_set_ids,
            user_sets=user_sets,
        )
        self._save_state()
        apply_theme_settings(updated.settings)
        self._rebuild_set_list(select_id=updated.id)

    def _save_state(self) -> None:
        try:
            self.store.save(self.state)
        except Exception as ex:
            QMessageBox.warning(self, "Uyarı", str(ex))
