from keyring.errors import KeyringError
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QFormLayout, QGroupBox,
    QLineEdit, QPushButton, QCheckBox, QSpinBox, QMessageBox
)

from ciekit.core.settings import DEFAULT_TSA_URL

class SettingsWidget(QWidget):
    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self._setup_ui()
        self._load_values()

    def _setup_ui(self):
        root = QVBoxLayout(self)

        # Gruppo TSA
        tsa_box = QGroupBox("Server Marca Temporale (RFC 3161)")
        tsa_form = QFormLayout(tsa_box)

        self.tsa_url_edit = QLineEdit()
        self.tsa_url_edit.setPlaceholderText(f"es. {DEFAULT_TSA_URL}")
        self.tsa_user_edit = QLineEdit()
        self.tsa_user_edit.setPlaceholderText("Opzionale")
        self.tsa_pass_edit = QLineEdit()
        self.tsa_pass_edit.setEchoMode(QLineEdit.Password)
        self.tsa_pass_edit.setPlaceholderText("Opzionale")

        tsa_form.addRow("URL Server TSA predefinito:", self.tsa_url_edit)
        tsa_form.addRow("Username TSA:", self.tsa_user_edit)
        tsa_form.addRow("Password TSA:", self.tsa_pass_edit)
        root.addWidget(tsa_box)

        # Gruppo Proxy HTTP
        proxy_box = QGroupBox("Proxy HTTP per Verifica Revoca (OCSP / CRL)")
        proxy_form = QFormLayout(proxy_box)

        self.chk_proxy = QCheckBox("Usa proxy HTTP per la verifica dei certificati")
        self.chk_proxy.toggled.connect(self._on_proxy_toggled)

        self.proxy_addr_edit = QLineEdit()
        self.proxy_addr_edit.setPlaceholderText("es. proxy.azienda.local")

        self.proxy_port_spin = QSpinBox()
        self.proxy_port_spin.setRange(1, 65535)

        self.proxy_auth_edit = QLineEdit()
        self.proxy_auth_edit.setEchoMode(QLineEdit.Password)
        self.proxy_auth_edit.setPlaceholderText("utente:password (opzionale)")

        proxy_form.addRow(self.chk_proxy)
        proxy_form.addRow("Indirizzo Proxy:", self.proxy_addr_edit)
        proxy_form.addRow("Porta Proxy:", self.proxy_port_spin)
        proxy_form.addRow("Credenziali Proxy:", self.proxy_auth_edit)
        root.addWidget(proxy_box)

        # Pulsante Salva
        self.btn_save = QPushButton("Salva Impostazioni")
        self.btn_save.setObjectName("primaryBtn")
        self.btn_save.clicked.connect(self._on_save)
        root.addWidget(self.btn_save)
        root.addStretch()

    def _on_proxy_toggled(self, checked: bool):
        self.proxy_addr_edit.setEnabled(checked)
        self.proxy_port_spin.setEnabled(checked)
        self.proxy_auth_edit.setEnabled(checked)

    def _load_values(self):
        self.tsa_url_edit.setText(self.settings.tsa_url)
        self.tsa_user_edit.setText(self.settings.tsa_username)
        self.tsa_pass_edit.setText(self.settings.tsa_password)

        enabled = self.settings.proxy_enabled
        self.chk_proxy.setChecked(enabled)
        self.proxy_addr_edit.setText(self.settings.proxy_addr)
        self.proxy_port_spin.setValue(self.settings.proxy_port)
        self.proxy_auth_edit.setText(self.settings.proxy_auth)
        self._on_proxy_toggled(enabled)

    def _on_save(self):
        self.settings.tsa_url = self.tsa_url_edit.text()
        self.settings.tsa_username = self.tsa_user_edit.text()
        self.settings.proxy_enabled = self.chk_proxy.isChecked()
        self.settings.proxy_addr = self.proxy_addr_edit.text()
        self.settings.proxy_port = self.proxy_port_spin.value()
        try:
            self.settings.tsa_password = self.tsa_pass_edit.text()
            self.settings.proxy_auth = self.proxy_auth_edit.text()
        except KeyringError as exc:
            QMessageBox.critical(
                self,
                "Portachiavi non disponibile",
                f"Le password non sono state salvate: il portachiavi di sistema non è disponibile.\n{exc}",
            )
            return

        QMessageBox.information(self, "Impostazioni salvate", "Le preferenze sono state salvate correttamente.")
