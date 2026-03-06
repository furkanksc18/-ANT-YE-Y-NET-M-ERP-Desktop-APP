from __future__ import annotations

from PySide6.QtWidgets import QApplication, QMessageBox


def show_error_with_details(parent, summary: str, details: str) -> None:
    m = QMessageBox(parent)
    m.setIcon(QMessageBox.Icon.Critical)
    m.setWindowTitle("Hata")
    m.setText(str(summary or ""))
    m.setDetailedText(str(details or ""))

    copy_btn = m.addButton("Kopyala", QMessageBox.ButtonRole.ActionRole)
    m.addButton(QMessageBox.StandardButton.Ok)

    m.exec()

    try:
        if m.clickedButton() == copy_btn:
            QApplication.clipboard().setText(str(details or ""))
    except Exception:
        pass
