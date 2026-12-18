from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QProgressBar, QPushButton,
    QSpinBox, QVBoxLayout, QWidget,
)

from ciekit.core.errors import PinError
from ciekit.core.formats import FORMATS, PADES, guess_format, plan_outputs, unsupported_inputs
from ciekit.core.stamp_generator import generate_default_stamp_png
from ciekit.ui.drop_zone import FileDropZone
from ciekit.ui.pdf_picker import PdfSignaturePickerDialog, pdf_page_count


class _SignSignals(QObject):
    progress = Signal(int, str)


@dataclass
class _Outcome:
    source: str
    output: str
    error: str | None = None
    timestamp_error: str | None = None


@dataclass
class _BatchResult:
    outcomes: list[_Outcome]
    aborted: str | None = None  # errore PIN che ha interrotto il lotto


class SignWidget(QWidget):
    def __init__(self, cie_service, sign_service, card_thread, settings):
        super().__init__()
        self.cie_service = cie_service
        self.sign_service = sign_service
        self.card_thread = card_thread
        self.settings = settings
        self._custom_image_bytes: bytes | None = None
        self._format_auto = True  # False dopo una scelta manuale del formato

        self._signals = _SignSignals()
        self._signals.progress.connect(self._on_progress)

        self._setup_ui()
        self.refresh_cards()
        self.refresh_tsa_label()

    def _setup_ui(self):
        root = QVBoxLayout(self)

        # 1. Area Drag & Drop + Lista File separata
        files_box = QGroupBox("Documenti da firmare")
        files_vbox = QVBoxLayout(files_box)

        self.drop_zone = FileDropZone(
            placeholder="Trascina qui uno o più documenti da firmare\noppure clicca per selezionarli dal computer",
            allow_multiple=True,
        )
        self.drop_zone.files_selected.connect(self._on_files_updated)
        files_vbox.addWidget(self.drop_zone)

        list_row = QHBoxLayout()
        self.files_list = QListWidget()
        self.files_list.setMaximumHeight(105)
        self.files_list.setToolTip("Elenco dei documenti selezionati per la firma")
        list_row.addWidget(self.files_list, 1)

        list_btns = QVBoxLayout()
        btn_add_more = QPushButton("Aggiungi...")
        btn_add_more.clicked.connect(self._on_add_more_files)

        btn_remove_sel = QPushButton("Rimuovi")
        btn_remove_sel.clicked.connect(self._on_remove_selected_file)

        btn_clear_all = QPushButton("Svuota")
        btn_clear_all.clicked.connect(self.drop_zone.clear_files)

        list_btns.addWidget(btn_add_more)
        list_btns.addWidget(btn_remove_sel)
        list_btns.addWidget(btn_clear_all)
        list_btns.addStretch()
        list_row.addLayout(list_btns)

        files_vbox.addLayout(list_row)
        root.addWidget(files_box)

        # 2. Formato e CIE
        opts_box = QGroupBox("Parametri Firma")
        form = QFormLayout(opts_box)

        self.card_combo = QComboBox()
        btn_reload_cards = QPushButton("Aggiorna")
        btn_reload_cards.clicked.connect(self.refresh_cards)
        card_row = QHBoxLayout()
        card_row.addWidget(self.card_combo, 1)
        card_row.addWidget(btn_reload_cards)
        form.addRow("CIE Abbinata:", card_row)

        self.format_combo = QComboBox()
        for fmt in FORMATS:
            self.format_combo.addItem(fmt.label, fmt)
        self.format_combo.currentIndexChanged.connect(self._on_format_changed)
        self.format_combo.activated.connect(self._on_format_chosen_by_user)
        form.addRow("Formato Firma:", self.format_combo)

        self.pin_edit = QLineEdit()
        self.pin_edit.setEchoMode(QLineEdit.Password)
        self.pin_edit.setPlaceholderText("PIN CIE (8 cifre)")
        self.pin_edit.setMaxLength(8)
        form.addRow("PIN CIE:", self.pin_edit)

        root.addWidget(opts_box)

        # 3. Opzioni grafiche PAdES
        self.pades_box = QGroupBox("Firma Grafica PAdES (opzionale - lascia 0 per firma invisibile)")
        pades_vbox = QVBoxLayout(self.pades_box)

        pades_top = QHBoxLayout()
        btn_pick_pdf = QPushButton("Posiziona visivamente sul PDF...")
        btn_pick_pdf.clicked.connect(self._on_open_pdf_picker)

        self.btn_pick_img = QPushButton("Carica immagine timbro (opzionale)...")
        self.btn_pick_img.clicked.connect(self._on_pick_stamp_image)

        pades_top.addWidget(btn_pick_pdf)
        pades_top.addWidget(self.btn_pick_img)
        pades_vbox.addLayout(pades_top)

        pades_layout = QHBoxLayout()
        self.spin_page = QSpinBox()
        self.spin_page.setRange(1, 9999)

        def _fraction_spin() -> QDoubleSpinBox:
            spin = QDoubleSpinBox()
            spin.setDecimals(4)
            spin.setRange(0.0, 1.0)
            spin.setSingleStep(0.01)
            return spin

        self.spin_x = _fraction_spin()
        self.spin_y = _fraction_spin()
        self.spin_w = _fraction_spin()
        self.spin_h = _fraction_spin()

        for lbl, widget in [
            ("Pagina:", self.spin_page),
            ("X:", self.spin_x),
            ("Y (dal basso):", self.spin_y),
            ("Largh.:", self.spin_w),
            ("Alt.:", self.spin_h),
        ]:
            pades_layout.addWidget(QLabel(lbl))
            pades_layout.addWidget(widget)

        pades_vbox.addLayout(pades_layout)
        self.pades_box.setVisible(False)
        root.addWidget(self.pades_box)

        # 4. Marca temporale RFC 3161 (token separato .tsr)
        tsa_box = QGroupBox("Marca Temporale (RFC 3161)")
        tsa_layout = QVBoxLayout(tsa_box)
        self.chk_tsa = QCheckBox("Genera anche la marca temporale del file firmato (file .tsr separato)")
        self.tsa_label = QLabel()
        tsa_layout.addWidget(self.chk_tsa)
        tsa_layout.addWidget(self.tsa_label)
        root.addWidget(tsa_box)

        # 5. Progresso e Avvio
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.status_label = QLabel("")
        root.addWidget(self.progress_bar)
        root.addWidget(self.status_label)

        self.btn_sign = QPushButton("Firma Documento")
        self.btn_sign.setObjectName("primaryBtn")
        self.btn_sign.setStyleSheet("padding: 10px;")
        self.btn_sign.clicked.connect(self._on_sign)
        root.addWidget(self.btn_sign)
        root.addStretch()

    def refresh_cards(self):
        def done(pans):
            selected = self.card_combo.currentText()
            self.card_combo.clear()
            self.card_combo.addItems(pans)
            if selected in pans:
                self.card_combo.setCurrentText(selected)

        def err(msg):
            self.card_combo.clear()
            self.status_label.setText(f"Impossibile elencare le CIE abbinate: {msg}")

        self.card_thread.submit(self.cie_service.list_enrolled_cards, on_done=done, on_error=err, background=True)

    def refresh_tsa_label(self):
        url = self.settings.tsa_url or "non configurato"
        self.tsa_label.setText(f"Server TSA: {url} (modificabile in Impostazioni)")

    def _on_add_more_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Aggiungi uno o più file", str(Path.home()), "Tutti i file (*)"
        )
        if paths:
            self.drop_zone.set_files(paths, append=True)

    def _on_remove_selected_file(self):
        row = self.files_list.currentRow()
        if row >= 0:
            self.drop_zone.remove_file_at(row)

    def _on_files_updated(self, paths: list[str]):
        self.files_list.clear()
        for p_str in paths:
            p = Path(p_str)
            item = QListWidgetItem(f"{p.name}   ({p.parent})")
            item.setToolTip(p_str)
            self.files_list.addItem(item)

        if not paths:
            self._format_auto = True
        elif self._format_auto:
            self.format_combo.setCurrentIndex(FORMATS.index(guess_format(paths)))

        if len(paths) > 1:
            self.btn_sign.setText(f"Firma {len(paths)} Documenti (Batch)")
        else:
            self.btn_sign.setText("Firma Documento")

    def _on_format_chosen_by_user(self, _index: int):
        self._format_auto = False

    def _on_format_changed(self, _index: int):
        self.pades_box.setVisible(self.format_combo.currentData() is PADES)

    def _on_open_pdf_picker(self):
        in_file = self.drop_zone.current_file()
        if not in_file or not in_file.lower().endswith(".pdf"):
            QMessageBox.warning(self, "PDF mancante", "Seleziona prima un file PDF nella lista.")
            return
        dlg = PdfSignaturePickerDialog(in_file, self)
        if dlg.load_failed:
            QMessageBox.warning(self, "PDF non leggibile", f"Impossibile aprire l'anteprima di:\n{in_file}")
            return
        if dlg.exec() and dlg.selected_coords:
            self.spin_page.setValue(dlg.selected_page + 1)
            x, y, w, h = dlg.selected_coords
            self.spin_x.setValue(x)
            self.spin_y.setValue(y)
            self.spin_w.setValue(w)
            self.spin_h.setValue(h)

    def _on_pick_stamp_image(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Seleziona immagine timbro", str(Path.home()), "Immagini (*.png *.jpg *.jpeg)"
        )
        if path:
            self._custom_image_bytes = Path(path).read_bytes()
            self.btn_pick_img.setText(f"Timbro: {Path(path).name}")

    def _on_progress(self, pct: int, msg: str):
        self.progress_bar.setValue(pct)
        if msg:
            self.status_label.setText(msg)

    def _choose_outputs(self, files: list[str], fmt) -> list[Path] | None:
        """Chiede dove salvare; None se l'utente annulla."""
        if len(files) == 1:
            default_out = plan_outputs(files, fmt)[0]
            out, _ = QFileDialog.getSaveFileName(self, "Salva documento firmato", str(default_out), "Tutti i file (*)")
            if not out:
                return None
            if Path(out) == Path(files[0]):
                QMessageBox.warning(self, "Percorso non valido", "Il file firmato non può sovrascrivere l'originale.")
                return None
            return [Path(out)]

        chosen_dir = QFileDialog.getExistingDirectory(
            self, "Scegli cartella di destinazione per i file firmati", str(Path(files[0]).parent)
        )
        if not chosen_dir:
            return None
        outputs = plan_outputs(files, fmt, Path(chosen_dir))
        existing = [str(o) for o in outputs if o.exists()]
        if existing:
            reply = QMessageBox.question(
                self,
                "Sovrascrivere i file?",
                "Questi file esistono già e verranno sovrascritti:\n" + "\n".join(existing),
                QMessageBox.Yes | QMessageBox.No,
            )
            if reply != QMessageBox.Yes:
                return None
        return outputs

    def _on_sign(self):
        files = self.drop_zone.current_files()
        if not files:
            QMessageBox.warning(self, "File mancanti", "Trascina o seleziona prima uno o più file da firmare.")
            return

        pan = self.card_combo.currentText().strip()
        if not pan:
            QMessageBox.warning(self, "CIE mancante", "Nessuna CIE abbinata selezionata.")
            return

        fmt = self.format_combo.currentData()
        wrong_type = unsupported_inputs(files, fmt)
        if wrong_type:
            QMessageBox.warning(
                self,
                "Formato non compatibile",
                f"{fmt.label} richiede file {fmt.input_suffix}:\n" + "\n".join(wrong_type),
            )
            return

        page = self.spin_page.value() - 1
        x, y, w, h = self.spin_x.value(), self.spin_y.value(), self.spin_w.value(), self.spin_h.value()
        visible = fmt is PADES and w > 0 and h > 0
        if visible:
            short = [f for f in files if pdf_page_count(f) <= page]
            if short:
                QMessageBox.warning(
                    self,
                    "Pagina inesistente",
                    f"Questi PDF non hanno la pagina {page + 1} (o non sono leggibili):\n" + "\n".join(short),
                )
                return

        outputs = self._choose_outputs(files, fmt)
        if outputs is None:
            return

        pin = self.pin_edit.text().strip()
        custom_img = self._custom_image_bytes
        tsa = None
        if self.chk_tsa.isChecked():
            tsa = (self.settings.tsa_url, self.settings.tsa_username, self.settings.tsa_password)
        is_batch = len(files) > 1
        total = len(files)

        self.setEnabled(False)
        self.progress_bar.setValue(0)
        self.status_label.setText("Appoggia la CIE sul lettore, firma in corso...")

        def job() -> _BatchResult:
            holder = None
            if visible and not custom_img:
                details = self.cie_service.get_card_details(pan)
                holder = (details.full_name, details.fiscal_code)

            result = _BatchResult(outcomes=[])
            for idx, (src, out) in enumerate(zip(files, outputs, strict=True)):
                prefix = f"[{idx + 1}/{total}] " if is_batch else ""

                def _item_prog(pct: int, msg: str, i=idx, prefix=prefix):
                    self._signals.progress.emit(int((i * 100 + pct) / total), f"{prefix}{msg}")

                outcome = _Outcome(source=src, output=str(out))
                result.outcomes.append(outcome)
                img_data = custom_img
                if holder:
                    img_data = generate_default_stamp_png(*holder)
                try:
                    self.sign_service.sign_document(
                        in_file=src,
                        out_file=str(out),
                        fmt=fmt,
                        pin=pin,
                        pan=pan,
                        page=page,
                        x=x,
                        y=y,
                        w=w,
                        h=h,
                        image_data=img_data if visible else None,
                        on_progress=_item_prog,
                    )
                except PinError as exc:
                    # Un PIN errato ripetuto su ogni file bloccherebbe la carta.
                    outcome.error = str(exc)
                    result.aborted = str(exc)
                    return result
                except Exception as exc:
                    outcome.error = str(exc)
                    continue

                if tsa:
                    self._signals.progress.emit(int((idx + 0.9) * 100 / total), f"{prefix}Marca temporale...")
                    try:
                        self.sign_service.create_timestamp_token(
                            in_file=str(out),
                            tsa_url=tsa[0],
                            out_token_path=f"{out}.tsr",
                            tsa_username=tsa[1],
                            tsa_password=tsa[2],
                        )
                    except Exception as exc:
                        outcome.timestamp_error = str(exc)
            return result

        def done(result: _BatchResult):
            self.setEnabled(True)
            self.pin_edit.clear()
            self.progress_bar.setValue(100)
            self._show_summary(result, total)

        def err(msg):
            self.setEnabled(True)
            self.pin_edit.clear()
            self.status_label.setText("Errore durante la firma.")
            QMessageBox.critical(self, "Errore Firma", msg)

        self.card_thread.submit(job, on_done=done, on_error=err)

    def _show_summary(self, result: _BatchResult, total: int):
        signed = [o for o in result.outcomes if o.error is None]
        failed = [o for o in result.outcomes if o.error is not None]
        ts_failed = [o for o in signed if o.timestamp_error]
        skipped = total - len(result.outcomes)

        lines = [f"Firmati: {len(signed)} di {total}"]
        lines += [f"  {o.output}" for o in signed]
        if failed:
            lines.append("Non firmati:")
            lines += [f"  {Path(o.source).name}: {o.error}" for o in failed]
        if skipped:
            lines.append(f"Non elaborati: {skipped} (lotto interrotto)")
        if ts_failed:
            lines.append("Firmati ma senza marca temporale:")
            lines += [f"  {Path(o.output).name}: {o.timestamp_error}" for o in ts_failed]

        text = "\n".join(lines)
        if failed or ts_failed or result.aborted:
            self.status_label.setText("Firma completata con errori." if signed else "Firma non riuscita.")
            QMessageBox.warning(self, "Esito firma", text)
        else:
            self.status_label.setText("Firma completata!")
            QMessageBox.information(self, "Firma completata", text)
