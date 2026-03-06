from __future__ import annotations

from typing import Any

from PySide6.QtGui import QFont, QColor
from PySide6.QtWidgets import QApplication

from qfluentwidgets import Theme, setTheme, setThemeColor


def _get_num(v: Any, default: float) -> float:
    try:
        return float(v)
    except Exception:
        return float(default)


_QSS_START = "/*APP_APPEARANCE_START*/"
_QSS_END = "/*APP_APPEARANCE_END*/"


def _merge_app_stylesheet(existing: str, injected: str) -> str:
    src = existing or ""
    start = src.find(_QSS_START)
    end = src.find(_QSS_END)
    if start != -1 and end != -1 and end > start:
        before = src[:start].rstrip()
        after = src[end + len(_QSS_END) :].lstrip()
        src = (before + "\n" + after).strip()
    if injected.strip():
        block = f"{_QSS_START}\n{injected.strip()}\n{_QSS_END}"
        if src.strip():
            return (src.rstrip() + "\n\n" + block).strip() + "\n"
        return block + "\n"
    return src


def _density_qss(density: str) -> str:
    d = str(density or "normal").lower()
    if d == "tight":
        btn_pad = "4px 10px"
        field_pad = "4px 8px"
        min_h = 26
    elif d == "comfortable":
        btn_pad = "8px 14px"
        field_pad = "8px 10px"
        min_h = 36
    else:
        btn_pad = "6px 12px"
        field_pad = "6px 9px"
        min_h = 30

    return (
        "QPushButton{padding:%s;min-height:%dpx;}"
        "QToolButton{padding:%s;min-height:%dpx;}"
        "QLineEdit{padding:%s;min-height:%dpx;}"
        "QComboBox{padding:%s;min-height:%dpx;}"
        "QSpinBox{padding:%s;min-height:%dpx;}"
        "QDoubleSpinBox{padding:%s;min-height:%dpx;}"
        % (btn_pad, min_h, btn_pad, min_h, field_pad, min_h, field_pad, min_h, field_pad, min_h, field_pad, min_h)
    )


def apply_theme_settings(settings: dict[str, Any]) -> None:
    theme = str(settings.get("theme") or "light").lower()
    if theme == "dark":
        setTheme(Theme.DARK)
    else:
        setTheme(Theme.LIGHT)

    accent = settings.get("accent_color")
    if accent:
        try:
            setThemeColor(QColor(str(accent)))
        except Exception:
            pass

    app = QApplication.instance()
    if app is not None:
        scale = _get_num(settings.get("font_scale"), 1.0)
        try:
            base = app.font()
        except Exception:
            base = QFont()
        try:
            size = float(base.pointSizeF())
            if size <= 0:
                size = float(base.pointSize())
            if size <= 0:
                size = 10.0
            base.setPointSizeF(max(6.0, size * max(0.6, min(2.5, scale))))
            app.setFont(base)
        except Exception:
            pass

        radius = settings.get("corner_radius")
        density = settings.get("density")
        try:
            r = int(radius)
        except Exception:
            r = 0

        qss_parts: list[str] = []
        if r > 0:
            qss_parts.append(
                "QPushButton{border-radius:%dpx;}"
                "QToolButton{border-radius:%dpx;}"
                "QLineEdit{border-radius:%dpx;}"
                "QComboBox{border-radius:%dpx;}"
                "QTextEdit{border-radius:%dpx;}"
                "QPlainTextEdit{border-radius:%dpx;}"
                "QSpinBox{border-radius:%dpx;}"
                "QDoubleSpinBox{border-radius:%dpx;}" % (r, r, r, r, r, r, r, r)
            )

        qss_parts.append(_density_qss(str(density or "normal")))

        try:
            injected = "".join(qss_parts)
            merged = _merge_app_stylesheet(app.styleSheet(), injected)
            app.setStyleSheet(merged)
        except Exception:
            pass
