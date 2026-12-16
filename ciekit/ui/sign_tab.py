from pathlib import Path
from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QGroupBox,
    QLineEdit, QPushButton, QLabel, QMessageBox, QFileDialog,
    QComboBox, QCheckBox, QProgressBar, QDoubleSpinBox, QSpinBox,
    QListWidget, QListWidgetItem
)
from ciekit.core.stamp_generator import generate_default_stamp_png
from ciekit.ui.drop_zone import FileDropZone
from ciekit.ui.pdf_picker import PdfSignaturePickerDialog

class _SignSignals(QObject):
    progress = Signal(int, str)

class SignWidget(QWidget):
    def __init__(self, cie_service, sign_service, card_thread, settings):
        super().__init__()
        self.cie_service = cie_service
        self.sign_service = sign_service
        self.card_thread = card_thread
        self.settings = settings
        self._custom_image_bytes: bytes | None = None

        self._signals = _SignSignals()
        self._signals.progress.connect(self._on_progress)

        self._setup_ui()
        self.refresh_cards()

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
        self.format_combo.addItems(["CAdES (.p7m)", "PAdES (.pdf)", "XAdES (.xml)"])
        self.format_combo.currentIndexChanged.connect(self._on_format_changed)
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
        self.spin_page.setRange(0, 9999)
        self.spin_x = QDoubleSpinBox()
        self.spin_x.setDecimals(4)
        self.spin_x.setRange(0.0, 1.0)
        self.spin_x.setSingleStep(0.01)
        self.spin_y = QDoubleSpinBox()
        self.spin_y.setDecimals(4)
        self.spin_y.setRange(0.0, 1.0)
        self.spin_y.setSingleStep(0.01)
        self.spin_w = QDoubleSpinBox()
        self.spin_w.setDecimals(4)
        self.spin_w.setRange(0.0, 1.0)
        self.spin_w.setSingleStep(0.01)
        self.spin_h = QDoubleSpinBox()
        self.spin_h.setDecimals(4)
        self.spin_h.setRange(0.0, 1.0)
        self.spin_h.setSingleStep(0.01)

        for lbl, widget in [
            ("Pagina (0-based):", self.spin_page),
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

        # 4. Marca temporale RFC 3161
        tsa_box = QGroupBox("Marca Temporale (RFC 3161)")
        tsa_layout = QFormLayout(tsa_box)
        self.chk_tsa = QCheckBox("Applica marca temporale al file firmato")
        self.chk_tsa.toggled.connect(self._on_tsa_toggled)
        self.tsa_url_edit = QLineEdit(self.settings.tsa_url)
        self.tsa_url_edit.setEnabled(False)
        tsa_layout.addRow(self.chk_tsa)
        tsa_layout.addRow("URL Server TSA:", self.tsa_url_edit)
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
            self.card_combo.clear()
            for pan in pans:
                self.card_combo.addItem(pan)

        self.card_thread.submit(self.cie_service.list_enrolled_cards, on_done=done)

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
            self.btn_sign.setText("Firma Documento")
            return

        if len(paths) > 1:
            self.btn_sign.setText(f"Firma {len(paths)} Documenti (Batch)")
        else:
            self.btn_sign.setText("Firma Documento")

        if all(p.lower().endswith(".pdf") for p in paths):
            self.format_combo.setCurrentIndex(1)
        elif all(p.lower().endswith(".xml") for p in paths):
            self.format_combo.setCurrentIndex(2)
        else:
            self.format_combo.setCurrentIndex(0)

    def _on_format_changed(self, index: int):
        self.pades_box.setVisible(index == 1)

    def _on_open_pdf_picker(self):
        in_file = self.drop_zone.current_file()
        if not in_file or not in_file.lower().endswith(".pdf"):
            QMessageBox.warning(self, "PDF mancante", "Seleziona prima un file PDF nella lista.")
            return
        dlg = PdfSignaturePickerDialog(in_file, self)
        if dlg.exec():
            self.spin_page.setValue(dlg.selected_page)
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

    def _on_tsa_toggled(self, checked: bool):
        self.tsa_url_edit.setEnabled(checked)

    def _on_progress(self, pct: int, msg: str):
        self.progress_bar.setValue(pct)
        if msg:
            self.status_label.setText(msg)

    @staticmethod
    def _compute_output_path(in_file: str, sig_type: str, out_dir: Path | None = None) -> str:
        p = Path(in_file)
        target_dir = out_dir if out_dir else p.parent
        if sig_type == "CAdES":
            return str(target_dir / f"{p.name}.p7m")
        if sig_type == "PAdES":
            return str(target_dir / f"{p.stem}_signed{p.suffix}")
        return str(target_dir / f"{p.stem}_signed.xml")

    def _on_sign(self):
        files = self.drop_zone.current_files()
        if not files:
            QMessageBox.warning(self, "File mancanti", "Trascina o seleziona prima uno o più file da firmare.")
            return

        pan = self.card_combo.currentText().strip()
        if not pan:
            QMessageBox.warning(self, "CIE mancante", "Nessuna CIE abbinata selezionata.")
            return

        pin = self.pin_edit.text().strip()
        sig_type = self.format_combo.currentText().split(" ")[0]

        is_batch = len(files) > 1
        single_out_file = ""
        batch_out_dir: Path | None = None

        if not is_batch:
            default_out = self._compute_output_path(files[0], sig_type)
            single_out_file, _ = QFileDialog.getSaveFileName(
                self, "Salva documento firmato", default_out, "Tutti i file (*)"
            )
            if not single_out_file:
                return
        else:
            chosen_dir = QFileDialog.getExistingDirectory(
                self, "Scegli cartella di destinazione per i file firmati", str(Path(files[0]).parent)
            )
            if not chosen_dir:
                return
            batch_out_dir = Path(chosen_dir)

        use_tsa = self.chk_tsa.isChecked()
        tsa_url = self.tsa_url_edit.text().strip()
        page = self.spin_page.value()
        x, y, w, h = self.spin_x.value(), self.spin_y.value(), self.spin_w.value(), self.spin_h.value()
        custom_img = self._custom_image_bytes

        self.setEnabled(False)
        self.progress_bar.setValue(0)
        self.status_label.setText("Appoggia la CIE sul lettore, firma in corso...")

        def job():
            img_data = custom_img
            if sig_type == "PAdES" and w > 0 and h > 0 and not img_data:
                try:
                    details = self.cie_service.get_card_details(pan)
                    img_data = generate_default_stamp_png(details.full_name, details.fiscal_code)
                except Exception:
                    img_data = None

            total = len(files)
            saved_paths: list[str] = []

            for idx, f_path in enumerate(files):
                out_p = single_out_file if not is_batch else self._compute_output_path(f_path, sig_type, batch_out_dir)

                def _item_prog(pct: int, msg: str, i=idx):
                    overall = int(((i * 100) + pct) / total)
                    prefix = f"[{i + 1}/{total}] " if is_batch else ""
                    self._signals.progress.emit(overall, f"{prefix}{msg}")

                signed_path = self.sign_service.sign_document(
                    in_file=f_path,
                    out_file=out_p,
                    sig_type=sig_type,
                    pin=pin,
                    pan=pan,
                    page=page,
                    x=x,
                    y=y,
                    w=w,
                    h=h,
                    image_data=img_data,
                    on_progress=_item_prog,
                )
                if use_tsa and tsa_url:
                    self._signals.progress.emit(
                        int(((idx + 0.9) * 100) / total),
                        f"[{idx + 1}/{total}] Marca temporale..." if is_batch else "Marca temporale..."
                    )
                    self.sign_service.apply_timestamp(
                        in_file=signed_path,
                        tsa_url=tsa_url,
                        tsa_username=self.settings.tsa_username or None,
                        tsa_password=self.settings.tsa_password or None,
                        out_token_path=f"{signed_path}.tsr",
                    )
                saved_paths.append(signed_path)

            return saved_paths

        def done(saved_paths: list[str]):
            self.setEnabled(True)
            self.pin_edit.clear()
            self.progress_bar.setValue(100)
            self.status_label.setText("Firma completata!")
            if len(saved_paths) == 1:
                QMessageBox.information(self, "Firma completata", f"Documento firmato salvato in:\n{saved_paths[0]}")
            else:
                QMessageBox.information(
                    self,
                    "Firma Batch completata",
                    f"{len(saved_paths)} documenti firmati salvati in:\n{Path(saved_paths[0]).parent}"
                )

        def err(msg):
            self.setEnabled(True)
            self.status_label.setText("Errore durante la firma.")
            QMessageBox.critical(self, "Errore Firma", msg)

        self.card_thread.submit(job, on_done=done, on_error=err)
