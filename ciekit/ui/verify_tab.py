from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QMessageBox,
    QFileDialog, QTableWidget, QTableWidgetItem, QHeaderView
)
from ciekit.ui.drop_zone import FileDropZone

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
        self.summary_label.setStyleSheet(
            "padding: 8px; border-radius: 5px; background: #2b2b2b; color: #eee; font-weight: bold;"
        )
        root.addWidget(self.summary_label)

        # Tabella firmatari
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels([
            "Firmatario", "Data Firma", "Ente Certificatore", "Firma Valida", "Certificato / OCSP"
        ])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        root.addWidget(self.table, 1)

    def _on_file_chosen(self, path: str):
        self.btn_extract.setEnabled(path.lower().endswith(".p7m"))

    def _on_verify(self):
        in_file = self.drop_zone.current_file()
        if not in_file:
            QMessageBox.warning(self, "File mancante", "Trascina o seleziona prima un documento da verificare.")
            return

        self.setEnabled(False)
        self.summary_label.setText("Verifica firme e controllo revoca OCSP/CRL in corso...")
        self.summary_label.setStyleSheet(
            "padding: 8px; border-radius: 5px; background: #0d47a1; color: #e3f2fd; font-weight: bold;"
        )

        def job():
            if self.settings.proxy_enabled and self.settings.proxy_addr:
                return self.sign_service.verify_document(
                    in_file,
                    proxy_addr=self.settings.proxy_addr,
                    proxy_port=self.settings.proxy_port,
                    usr_pass=self.settings.proxy_auth or None,
                )
            return self.sign_service.verify_document(in_file)

        def done(results):
            self.setEnabled(True)
            self._populate_results(results)

        def err(msg):
            self.setEnabled(True)
            self.table.setRowCount(0)
            self.summary_label.setText("Verifica fallita")
            self.summary_label.setStyleSheet(
                "padding: 8px; border-radius: 5px; background: #5a1a1a; color: #f8d7da; font-weight: bold;"
            )
            QMessageBox.critical(self, "Errore Verifica", msg)

        self.card_thread.submit(job, on_done=done, on_error=err)

    def _populate_results(self, results):
        self.table.setRowCount(0)
        if not results:
            self.summary_label.setText("Nessuna firma digitale trovata nel documento.")
            self.summary_label.setStyleSheet(
                "padding: 8px; border-radius: 5px; background: #5a421a; color: #fff3cd; font-weight: bold;"
            )
            return

        all_valid = all(r.is_sign_valid and r.is_cert_valid for r in results)
        if all_valid:
            self.summary_label.setText(f"Documento VALIDO ({len(results)} firme verificate)")
            self.summary_label.setStyleSheet(
                "padding: 8px; border-radius: 5px; background: #1e4620; color: #d4edda; font-weight: bold;"
            )
        else:
            self.summary_label.setText("ATTENZIONE: Una o più firme o certificati NON sono validi!")
            self.summary_label.setStyleSheet(
                "padding: 8px; border-radius: 5px; background: #5a1a1a; color: #f8d7da; font-weight: bold;"
            )

        for row_idx, item in enumerate(results):
            self.table.insertRow(row_idx)
            self.table.setItem(row_idx, 0, QTableWidgetItem(item.holder))
            self.table.setItem(row_idx, 1, QTableWidgetItem(item.signing_time))
            self.table.setItem(row_idx, 2, QTableWidgetItem(item.issuer))
            self.table.setItem(row_idx, 3, QTableWidgetItem("SÌ" if item.is_sign_valid else "NO"))
            cert_txt = f"Valido (stato: {item.revocation_status})" if item.is_cert_valid else f"Non valido ({item.revocation_status})"
            self.table.setItem(row_idx, 4, QTableWidgetItem(cert_txt))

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

        def job():
            return self.sign_service.extract_p7m(in_file, out_file)

        def done(saved_path):
            self.setEnabled(True)
            QMessageBox.information(self, "Estrazione completata", f"File estratto salvato in:\n{saved_path}")

        def err(msg):
            self.setEnabled(True)
            QMessageBox.critical(self, "Errore Estrazione", msg)

        self.card_thread.submit(job, on_done=done, on_error=err)
