"""Entrypoint for the PySide6 desktop chess client."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication, QDialog

from .auth_dialog import AuthDialog
from .main_window import MainWindow


def main() -> int:
    """Launch the Chusss desktop client."""
    app = QApplication(sys.argv)
    auth_dialog = AuthDialog()
    if auth_dialog.exec() != QDialog.DialogCode.Accepted or auth_dialog.api_client is None:
        return 0

    window = MainWindow(auth_dialog.api_client)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
