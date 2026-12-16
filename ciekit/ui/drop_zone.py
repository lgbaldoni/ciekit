from pathlib import Path
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QVBoxLayout, QLabel, QFileDialog

class FileDropZone(QFrame):
    file_selected = Signal(str)
    files_selected = Signal(list)

    def __init__(
        self,
        placeholder: str = "Trascina qui un file oppure clicca per sfogliare...",
        file_filter: str = "Tutti i file (*)",
        allow_multiple: bool = False,
    ):
        super().__init__()
        self._placeholder = placeholder
        self._file_filter = file_filter
        self._allow_multiple = allow_multiple
        self._current_files: list[str] = []

        self.setAcceptDrops(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(68)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignCenter)

        self.label = QLabel(self._placeholder)
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setWordWrap(True)
        layout.addWidget(self.label)

        self._set_style(hovered=False, has_file=False)

    def _set_style(self, hovered: bool, has_file: bool):
        if hovered:
            self.setStyleSheet("""
                FileDropZone {
                    border: 2px dashed #3daee9;
                    border-radius: 8px;
                    background: rgba(61, 174, 233, 0.14);
                }
            """)
        elif has_file:
            self.setStyleSheet("""
                FileDropZone {
                    border: 2px solid #3daee9;
                    border-radius: 8px;
                    background: rgba(61, 174, 233, 0.06);
                }
            """)
        else:
            self.setStyleSheet("""
                FileDropZone {
                    border: 2px dashed palette(mid);
                    border-radius: 8px;
                    background: palette(base);
                }
                FileDropZone:hover {
                    border-color: #3daee9;
                }
            """)

    def set_file(self, path: str):
        self.set_files([path])

    def set_files(self, paths: list[str], append: bool = False):
        valid = [str(Path(p)) for p in paths if Path(p).is_file()]
        if not valid:
            return
        if not self._allow_multiple:
            self._current_files = [valid[0]]
        elif append:
            existing = set(self._current_files)
            for p in valid:
                if p not in existing:
                    self._current_files.append(p)
                    existing.add(p)
        else:
            self._current_files = valid

        self._refresh_label()
        self.file_selected.emit(self._current_files[0])
        self.files_selected.emit(list(self._current_files))

    def remove_file_at(self, index: int):
        if 0 <= index < len(self._current_files):
            self._current_files.pop(index)
            self._refresh_label()
            self.files_selected.emit(list(self._current_files))

    def clear_files(self):
        self._current_files.clear()
        self._refresh_label()
        self.files_selected.emit([])

    def _refresh_label(self):
        count = len(self._current_files)
        if count == 0:
            self.label.setText(self._placeholder)
            self._set_style(hovered=False, has_file=False)
        elif count == 1 and not self._allow_multiple:
            p = Path(self._current_files[0])
            self.label.setText(f"<b>{p.name}</b><br><span style='font-size:9pt; color:gray;'>{p.parent}</span>")
            self._set_style(hovered=False, has_file=True)
        else:
            self.label.setText(
                f"<b>{count} {'documento pronto' if count == 1 else 'documenti pronti per la firma'}</b><br>"
                "<span style='font-size:9pt; color:gray;'>Trascina qui altri file per aggiungerli alla lista</span>"
            )
            self._set_style(hovered=False, has_file=True)

    def current_file(self) -> str:
        return self._current_files[0] if self._current_files else ""

    def current_files(self) -> list[str]:
        return list(self._current_files)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            if self._allow_multiple:
                paths, _ = QFileDialog.getOpenFileNames(
                    self, "Aggiungi uno o più file", str(Path.home()), self._file_filter
                )
                if paths:
                    self.set_files(paths, append=True)
            else:
                path, _ = QFileDialog.getOpenFileName(
                    self, "Seleziona file", str(Path.home()), self._file_filter
                )
                if path:
                    self.set_file(path)
        super().mousePressEvent(event)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            urls = [u for u in event.mimeData().urls() if u.isLocalFile() and Path(u.toLocalFile()).is_file()]
            if urls:
                event.acceptProposedAction()
                self._set_style(hovered=True, has_file=bool(self._current_files))
                return
        event.ignore()

    def dragLeaveEvent(self, event):
        self._set_style(hovered=False, has_file=bool(self._current_files))
        super().dragLeaveEvent(event)

    def dropEvent(self, event):
        if event.mimeData().hasUrls():
            paths = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
            if any(Path(p).is_file() for p in paths):
                self.set_files(paths, append=self._allow_multiple)
                event.acceptProposedAction()
                return
        self._set_style(hovered=False, has_file=bool(self._current_files))
        event.ignore()
