from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QMessageBox, QProgressBar, QPushButton, QRadioButton,
    QTabWidget, QVBoxLayout, QWidget,
)
from smartcard.CardMonitoring import CardMonitor, CardObserver

from ciekit.ui.cie_facsimile import CIECardFacsimileWidget
from ciekit.ui.theme import status_qss


class _CardPresenceSignals(QObject):
    card_changed = Signal(bool, str)
    enroll_progress = Signal(int, str)


class _QtCardObserver(CardObserver):
    """Inoltra al thread UI gli eventi del thread di monitoraggio di pyscard."""

    def __init__(self, signals: _CardPresenceSignals):
        super().__init__()
        self.signals = signals

    def update(self, observable, actions):
        added, removed = actions
        if added:
            self.signals.card_changed.emit(True, str(added[0].reader))
        elif removed:
            self.signals.card_changed.emit(False, str(removed[0].reader))


class _ChipSecretDialog(QDialog):
    """Chiede il CAN (consigliato, non consuma tentativi PIN) o il PIN."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Lettura dati chip CIE")
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Appoggia la CIE sul lettore."))

        self.radio_can = QRadioButton("CAN (6 cifre stampate sul fronte della carta)")
        self.radio_pin = QRadioButton("PIN (8 cifre) - per lettori senza supporto PACE")
        self.radio_can.setChecked(True)
        layout.addWidget(self.radio_can)
        layout.addWidget(self.radio_pin)

        self.secret_edit = QLineEdit()
        self.secret_edit.setEchoMode(QLineEdit.Password)
        layout.addWidget(self.secret_edit)
        self.radio_can.toggled.connect(self._update_field)
        self._update_field()

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _update_field(self):
        use_can = self.radio_can.isChecked()
        self.secret_edit.clear()
        self.secret_edit.setMaxLength(6 if use_can else 8)
        self.secret_edit.setPlaceholderText("CAN (6 cifre)" if use_can else "PIN (8 cifre)")

    def secret(self) -> str:
        return self.secret_edit.text().strip()

    def use_can(self) -> bool:
        return self.radio_can.isChecked()


class CIEManagementWidget(QWidget):
    def __init__(self, service, card_thread):
        super().__init__()
        self.service = service
        self.card_thread = card_thread
        self._busy = False
        self._polling = False

        self._signals = _CardPresenceSignals()
        self._signals.card_changed.connect(self._on_card_presence_changed)
        self._signals.enroll_progress.connect(self._on_enroll_progress)

        self._setup_ui()
        self._refresh_enrolled_list()

        self._card_monitor = None
        self._card_observer = None
        QTimer.singleShot(150, self._init_card_monitor)

        self.reader_timer = QTimer(self)
        self.reader_timer.timeout.connect(self._poll_readers)
        self.reader_timer.start(2500)
        self._poll_readers()

    def _init_card_monitor(self):
        # Il monitor notifica come "inserite" anche le carte già presenti all'avvio.
        try:
            monitor = CardMonitor()
            observer = _QtCardObserver(self._signals)
            monitor.addObserver(observer)
        except Exception as exc:
            self.card_presence_label.setText(f"Monitoraggio carte non disponibile: {exc}")
            self.card_presence_label.setStyleSheet(status_qss("warn"))
            return
        self._card_monitor, self._card_observer = monitor, observer

    def _setup_ui(self):
        root = QVBoxLayout(self)

        self.reader_label = QLabel("Ricerca lettori PC/SC in corso...")
        self.reader_label.setStyleSheet(status_qss("neutral"))
        root.addWidget(self.reader_label)

        self.card_presence_label = QLabel("Nessuna carta appoggiata sul lettore.")
        self.card_presence_label.setStyleSheet(status_qss("neutral"))
        root.addWidget(self.card_presence_label)

        tabs = QTabWidget()
        tabs.addTab(self._build_enrolled_tab(), "CIE Abbinate")
        tabs.addTab(self._build_enroll_tab(), "Nuovo Abbinamento")
        tabs.addTab(self._build_pin_tab(), "Cambio PIN")
        tabs.addTab(self._build_puk_tab(), "Sblocco PUK")
        root.addWidget(tabs)

    def _build_enrolled_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)

        top_row = QHBoxLayout()
        self.enrolled_list = QListWidget()
        self.enrolled_list.setMaximumWidth(180)
        self.enrolled_list.currentTextChanged.connect(self._on_card_selected)
        top_row.addWidget(self.enrolled_list)

        self.facsimile = CIECardFacsimileWidget()
        top_row.addWidget(self.facsimile, 1)
        layout.addLayout(top_row)

        chip_row = QHBoxLayout()
        self.btn_read_dgs = QPushButton("Mostra foto e dati dal chip (CAN o PIN)")
        self.btn_read_dgs.setObjectName("primaryBtn")
        self.btn_read_dgs.clicked.connect(self._on_read_chip_dgs)

        self.btn_hide_dgs = QPushButton("Nascondi foto")
        self.btn_hide_dgs.setEnabled(False)
        self.btn_hide_dgs.clicked.connect(self._on_hide_chip_dgs)

        chip_row.addWidget(self.btn_read_dgs)
        chip_row.addWidget(self.btn_hide_dgs)
        layout.addLayout(chip_row)

        btn_row = QHBoxLayout()
        self.btn_export_cert = QPushButton("Esporta Certificato (.cer / .pem)")
        self.btn_export_cert.clicked.connect(self._on_export_cert)
        self.btn_unenroll = QPushButton("Rimuovi abbinamento CIE selezionata")
        self.btn_unenroll.clicked.connect(self._on_unenroll_selected)
        btn_row.addWidget(self.btn_export_cert)
        btn_row.addWidget(self.btn_unenroll)
        layout.addLayout(btn_row)
        return w

    def _build_enroll_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)

        detect_box = QGroupBox("Abbina nuova CIE")
        detect_layout = QVBoxLayout(detect_box)

        info_lbl = QLabel("Appoggia la CIE sul lettore, inserisci il PIN a 8 cifre e premi 'Abbina CIE'.")
        info_lbl.setWordWrap(True)
        detect_layout.addWidget(info_lbl)

        form = QFormLayout()
        self.enroll_pin = QLineEdit()
        self.enroll_pin.setEchoMode(QLineEdit.Password)
        self.enroll_pin.setPlaceholderText("PIN CIE (8 cifre)")
        self.enroll_pin.setMaxLength(8)
        form.addRow("PIN CIE:", self.enroll_pin)
        detect_layout.addLayout(form)

        self.enroll_progress = QProgressBar()
        self.enroll_progress.setRange(0, 100)
        self.enroll_progress.setValue(0)
        self.enroll_status = QLabel("")
        detect_layout.addWidget(self.enroll_progress)
        detect_layout.addWidget(self.enroll_status)

        self.btn_enroll = QPushButton("Abbina CIE")
        self.btn_enroll.setObjectName("primaryBtn")
        self.btn_enroll.clicked.connect(self._on_enroll)
        detect_layout.addWidget(self.btn_enroll)
        layout.addWidget(detect_box)
        layout.addStretch()
        return w

    @staticmethod
    def _password_field() -> QLineEdit:
        field = QLineEdit()
        field.setEchoMode(QLineEdit.Password)
        field.setMaxLength(8)
        return field

    def _build_pin_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        form = QFormLayout()

        self.old_pin = self._password_field()
        self.new_pin = self._password_field()
        self.confirm_pin = self._password_field()

        form.addRow("PIN Attuale:", self.old_pin)
        form.addRow("Nuovo PIN:", self.new_pin)
        form.addRow("Conferma Nuovo PIN:", self.confirm_pin)
        layout.addLayout(form)

        self.btn_change_pin = QPushButton("Cambia PIN")
        self.btn_change_pin.setObjectName("primaryBtn")
        self.btn_change_pin.clicked.connect(self._on_change_pin)
        layout.addWidget(self.btn_change_pin)
        layout.addStretch()
        return w

    def _build_puk_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        form = QFormLayout()

        self.puk_input = self._password_field()
        self.puk_new_pin = self._password_field()
        self.puk_confirm_pin = self._password_field()

        form.addRow("Codice PUK (8 cifre):", self.puk_input)
        form.addRow("Nuovo PIN:", self.puk_new_pin)
        form.addRow("Conferma Nuovo PIN:", self.puk_confirm_pin)
        layout.addLayout(form)

        self.btn_unblock = QPushButton("Sblocca PIN con PUK")
        self.btn_unblock.setObjectName("primaryBtn")
        self.btn_unblock.clicked.connect(self._on_unblock_puk)
        layout.addWidget(self.btn_unblock)
        layout.addStretch()
        return w

    def _on_card_presence_changed(self, present: bool, reader_name: str):
        if present:
            self.card_presence_label.setText(f"Carta rilevata su: {reader_name}")
            self.card_presence_label.setStyleSheet(status_qss("info"))
        else:
            self.card_presence_label.setText("Carta rimossa dal lettore.")
            self.card_presence_label.setStyleSheet(status_qss("neutral"))

    def _on_enroll_progress(self, pct: int, msg: str):
        self.enroll_progress.setValue(pct)
        if msg:
            self.enroll_status.setText(msg)

    def _poll_readers(self):
        if self._busy or self._polling:
            return
        self._polling = True

        def done(res):
            self._polling = False
            count, name = res
            self._update_reader_banner(count, name or "")

        def err(_):
            self._polling = False

        self.card_thread.submit(self.service.get_reader_status, on_done=done, on_error=err, background=True)

    def _run_task(self, task_fn, on_success):
        self._busy = True
        self.setEnabled(False)

        def done(res):
            self._busy = False
            self.setEnabled(True)
            on_success(res)

        def err(msg):
            self._busy = False
            self.setEnabled(True)
            QMessageBox.critical(self, "Errore CIE", msg)

        self.card_thread.submit(task_fn, on_done=done, on_error=err)

    def _clear_sensitive_fields(self):
        for field in (
            self.enroll_pin,
            self.old_pin,
            self.new_pin,
            self.confirm_pin,
            self.puk_input,
            self.puk_new_pin,
            self.puk_confirm_pin,
        ):
            field.clear()

    def _refresh_enrolled_list(self):
        def done(pans):
            self.enrolled_list.clear()
            self.enrolled_list.addItems(pans)
            if pans:
                self.enrolled_list.setCurrentRow(0)
            else:
                self._clear_details()

        def err(msg):
            self.enrolled_list.clear()
            self._clear_details()
            QMessageBox.warning(self, "CIE abbinate", f"Impossibile elencare le CIE abbinate:\n{msg}")

        self.card_thread.submit(self.service.list_enrolled_cards, on_done=done, on_error=err, background=True)

    def _clear_details(self):
        self.btn_hide_dgs.setEnabled(False)
        self.facsimile.clear_data()

    def _on_read_chip_dgs(self):
        dlg = _ChipSecretDialog(self)
        if not dlg.exec() or not dlg.secret():
            return
        secret, use_can = dlg.secret(), dlg.use_can()

        def done(dg_data):
            self.facsimile.set_chip_dgs(dg_data)
            self.btn_hide_dgs.setEnabled(True)

        self._run_task(lambda: self.service.read_chip_dgs(secret, use_can), done)

    def _on_hide_chip_dgs(self):
        item = self.enrolled_list.currentItem()
        if item:
            self._on_card_selected(item.text())
        else:
            self._clear_details()
        self.btn_hide_dgs.setEnabled(False)

    def _on_card_selected(self, pan: str):
        self._clear_details()
        if not pan:
            return

        def err(msg):
            QMessageBox.warning(self, "Dati CIE", f"Impossibile leggere i dati della CIE {pan}:\n{msg}")

        self.card_thread.submit(
            lambda: self.service.get_card_details(pan),
            on_done=self.facsimile.set_card_data,
            on_error=err,
            background=True,
        )

    def _on_export_cert(self):
        item = self.enrolled_list.currentItem()
        if not item:
            QMessageBox.warning(self, "Selezione mancante", "Seleziona una CIE dalla lista.")
            return
        pan = item.text()
        out_file, _ = QFileDialog.getSaveFileName(
            self,
            "Esporta certificato CIE",
            str(Path.home() / f"CIE_{pan}.cer"),
            "Certificato DER (*.cer);;Certificato PEM (*.pem)",
        )
        if not out_file:
            return
        self._run_task(
            lambda: self.service.export_certificate(pan, out_file),
            lambda path: QMessageBox.information(self, "Esportazione completata", f"Certificato salvato in:\n{path}"),
        )

    def _on_enroll(self):
        pin = self.enroll_pin.text().strip()
        self.enroll_progress.setValue(0)
        self.enroll_status.setText("Avvio abbinamento...")

        def job():
            return self.service.enroll_card(pin, on_progress=self._signals.enroll_progress.emit)

        def done(pan):
            self.enroll_progress.setValue(100)
            self.enroll_status.setText("Abbinamento completato!")
            self._clear_sensitive_fields()
            self._refresh_enrolled_list()
            QMessageBox.information(self, "Abbinamento completato", f"CIE abbinata con successo: {pan}")

        self._run_task(job, done)

    def _on_unenroll_selected(self):
        item = self.enrolled_list.currentItem()
        if not item:
            QMessageBox.warning(self, "Selezione mancante", "Seleziona una CIE dalla lista da rimuovere.")
            return
        pan = item.text()
        reply = QMessageBox.question(
            self,
            "Conferma rimozione",
            f"Vuoi davvero rimuovere l'abbinamento della CIE {pan}?",
            QMessageBox.Yes | QMessageBox.No,
        )
        if reply != QMessageBox.Yes:
            return

        def done(_):
            self._refresh_enrolled_list()
            QMessageBox.information(self, "Rimozione completata", f"Abbinamento rimosso per {pan}.")

        self._run_task(lambda: self.service.unenroll_card(pan), done)

    def _on_change_pin(self):
        old_p = self.old_pin.text().strip()
        new_p = self.new_pin.text().strip()
        if new_p != self.confirm_pin.text().strip():
            QMessageBox.warning(self, "Attenzione", "I due nuovi PIN non coincidono.")
            return

        def done(_):
            self._clear_sensitive_fields()
            QMessageBox.information(self, "Operazione completata", "PIN modificato con successo!")

        self._run_task(lambda: self.service.change_pin(old_p, new_p), done)

    def _on_unblock_puk(self):
        puk = self.puk_input.text().strip()
        new_p = self.puk_new_pin.text().strip()
        if new_p != self.puk_confirm_pin.text().strip():
            QMessageBox.warning(self, "Attenzione", "I due nuovi PIN non coincidono.")
            return

        def done(_):
            self._clear_sensitive_fields()
            QMessageBox.information(self, "Operazione completata", "PIN sbloccato e reimpostato con successo!")

        self._run_task(lambda: self.service.unblock_pin(puk, new_p), done)

    def _update_reader_banner(self, count: int, name: str):
        if count > 0:
            self.reader_label.setText(f"Lettore attivo ({count}): {name}")
            self.reader_label.setStyleSheet(status_qss("ok"))
        else:
            self.reader_label.setText("Nessun lettore PC/SC rilevato. Collega un lettore.")
            self.reader_label.setStyleSheet(status_qss("error"))

    def shutdown(self):
        """Ferma timer e monitor; il thread della carta è gestito dalla finestra principale."""
        self.reader_timer.stop()
        if self._card_monitor and self._card_observer:
            self._card_monitor.deleteObserver(self._card_observer)
