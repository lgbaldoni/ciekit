from PySide6.QtWidgets import (
    QFileDialog, QHBoxLayout, QHeaderView, QLabel, QMessageBox, QPushButton,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from ciekit.ui.drop_zone import FileDropZone
from ciekit.ui.theme import status_qss


class VerifyWidget(QWidget):
    def __init__(self, sign_service, card_thread, settings):
        super().__init__()
        self.sign_service = sign_service
        self.card_thread = card_thread
        self.settings = settings
        self._setup_ui()

    def _setup_ui(self):
        root = QVBoxLayout(self)

        # Area Drag & Drop
        self.drop_zone = FileDropZone(
            placeholder="Trascina qui il documento firmato (.p7m, .pdf, .xml)\noppure clicca per selezionarlo dal computer",
            file_filter="Documenti firmati (*.p7m *.pdf *.xml);;Tutti i file (*)"
        )
        self.drop_zone.file_selected.connect(self._on_file_chosen)
        root.addWidget(self.drop_zone)

        # Pulsanti azione
        actions_row = QHBoxLayout()
        self.btn_verify = QPushButton("Verifica Firme e Certificati")
        self.btn_verify.setObjectName("primaryBtn")
        self.btn_verify.clicked.connect(self._on_verify)

        self.btn_extract = QPushButton("Estrai contenuto (.p7m)")
        self.btn_extract.setEnabled(False)
        self.btn_extract.clicked.connect(self._on_extract_p7m)

        actions_row.addWidget(self.btn_verify)
        actions_row.addWidget(self.btn_extract)
        root.addLayout(actions_row)

        # Banner esito complessivo
        self.summary_label = QLabel("Nessun documento verificato.")
        self.summary_label.setStyleSheet(status_qss("neutral"))
        root.addWidget(self.summary_label)

        # Tabella firmatari
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels([
            "Firmatario", "Data Firma", "Ente Certificatore", "Firma Valida", "Certificato / Revoca"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        root.addWidget(self.table, 1)

    def _set_summary(self, text: str, kind: str):
        self.summary_label.setText(text)
        self.summary_label.setStyleSheet(status_qss(kind))

    def _on_file_chosen(self, path: str):
        self.btn_extract.setEnabled(path.lower().endswith(".p7m"))

    def _on_verify(self):
        in_file = self.drop_zone.current_file()
        if not in_file:
            QMessageBox.warning(self, "File mancante", "Trascina o seleziona prima un documento da verificare.")
            return

        proxy = {}
        if self.settings.proxy_enabled and self.settings.proxy_addr:
            proxy = {
                "proxy_addr": self.settings.proxy_addr,
                "proxy_port": self.settings.proxy_port,
                "usr_pass": self.settings.proxy_auth or None,
            }

        self.setEnabled(False)
        self._set_summary("Verifica firme e controllo revoca OCSP/CRL in corso...", "info")

        def done(results):
            self.setEnabled(True)
            self._populate_results(results)

        def err(msg):
            self.setEnabled(True)
            self.table.setRowCount(0)
            self._set_summary("Verifica fallita", "error")
            QMessageBox.critical(self, "Errore Verifica", msg)

        self.card_thread.submit(lambda: self.sign_service.verify_document(in_file, **proxy), on_done=done, on_error=err)

    def _populate_results(self, results):
        self.table.setRowCount(0)
        if not results:
            self._set_summary("Nessuna firma digitale trovata nel documento.", "warn")
            return

        if all(r.is_sign_valid and r.is_cert_valid for r in results):
            self._set_summary(f"Documento VALIDO ({len(results)} firme verificate)", "ok")
        else:
            self._set_summary("ATTENZIONE: Una o più firme o certificati NON sono validi!", "error")

        for row_idx, item in enumerate(results):
            self.table.insertRow(row_idx)
            self.table.setItem(row_idx, 0, QTableWidgetItem(item.holder))
            self.table.setItem(row_idx, 1, QTableWidgetItem(item.signing_time))
            self.table.setItem(row_idx, 2, QTableWidgetItem(item.issuer))
            self.table.setItem(row_idx, 3, QTableWidgetItem("SÌ" if item.is_sign_valid else "NO"))
            validity = "Valido" if item.is_cert_valid else "Non valido"
            self.table.setItem(row_idx, 4, QTableWidgetItem(f"{validity} ({item.revocation_label})"))

    def _on_extract_p7m(self):
        in_file = self.drop_zone.current_file()
        if not in_file.lower().endswith(".p7m"):
            return

        suggested_out = in_file[:-4]
        out_file, _ = QFileDialog.getSaveFileName(
            self, "Salva documento estratto", suggested_out, "Tutti i file (*)"
        )
        if not out_file:
            return

        self.setEnabled(False)

        def done(saved_path):
            self.setEnabled(True)
            QMessageBox.information(self, "Estrazione completata", f"File estratto salvato in:\n{saved_path}")

        def err(msg):
            self.setEnabled(True)
            QMessageBox.critical(self, "Errore Estrazione", msg)

        self.card_thread.submit(lambda: self.sign_service.extract_p7m(in_file, out_file), on_done=done, on_error=err)
