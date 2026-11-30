"""Login and registration dialog for the PySide6 desktop client."""

from __future__ import annotations

from typing import Optional

import httpx
from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .api_client import ChessApiClient


class AuthDialog(QDialog):
    """Modal dialog allowing the user to log in or register an account."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Chusss — Sign In")
        self.setMinimumWidth(360)
        self.api_client: Optional[ChessApiClient] = None

        layout = QVBoxLayout(self)

        server_row = QFormLayout()
        self.server_input = QLineEdit("http://localhost:8000")
        server_row.addRow("Server URL:", self.server_input)
        layout.addLayout(server_row)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_login_tab(), "Login")
        self.tabs.addTab(self._build_register_tab(), "Register")
        layout.addWidget(self.tabs)

    def _build_login_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        form = QFormLayout()

        self.login_user = QLineEdit()
        self.login_pass = QLineEdit()
        self.login_pass.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("Username:", self.login_user)
        form.addRow("Password:", self.login_pass)
        layout.addLayout(form)

        btn_row = QHBoxLayout()
        login_btn = QPushButton("Login")
        login_btn.clicked.connect(self._handle_login)
        btn_row.addStretch()
        btn_row.addWidget(login_btn)
        layout.addLayout(btn_row)
        return widget

    def _build_register_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        form = QFormLayout()

        self.reg_user = QLineEdit()
        self.reg_email = QLineEdit()
        self.reg_pass = QLineEdit()
        self.reg_pass.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("Username:", self.reg_user)
        form.addRow("Email:", self.reg_email)
        form.addRow("Password:", self.reg_pass)
        layout.addLayout(form)

        hint = QLabel("Username: 3-32 chars (letters, numbers, _). Password: 6+ chars.")
        hint.setStyleSheet("color: #666; font-size: 11px;")
        layout.addWidget(hint)

        btn_row = QHBoxLayout()
        reg_btn = QPushButton("Create Account")
        reg_btn.clicked.connect(self._handle_register)
        btn_row.addStretch()
        btn_row.addWidget(reg_btn)
        layout.addLayout(btn_row)
        return widget

    def _handle_login(self) -> None:
        client = ChessApiClient(self.server_input.text().strip())
        try:
            client.login(self.login_user.text().strip(), self.login_pass.text())
        except httpx.HTTPError as exc:
            QMessageBox.warning(self, "Login Failed", f"Could not log in:\n{exc}")
            client.close()
            return
        self.api_client = client
        self.accept()

    def _handle_register(self) -> None:
        client = ChessApiClient(self.server_input.text().strip())
        try:
            client.register(
                self.reg_user.text().strip(),
                self.reg_email.text().strip(),
                self.reg_pass.text(),
            )
        except httpx.HTTPError as exc:
            QMessageBox.warning(self, "Registration Failed", f"Could not register:\n{exc}")
            client.close()
            return
        self.api_client = client
        self.accept()
