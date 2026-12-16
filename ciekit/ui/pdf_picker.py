from PySide6.QtCore import QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtPdf import QPdfDocument
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QScrollArea
)

class _PdfPageCanvas(QLabel):
    selection_changed = Signal(tuple)  # (x_frac, y_bottom_frac, w_frac, h_frac)

    def __init__(self):
        super().__init__()
        self.setAlignment(Qt.AlignCenter)
        self.setCursor(Qt.CrossCursor)
        self._dragging = False
        self._start = QPoint()
        self._end = QPoint()
        self._sel_rect = QRect()

    def clear_selection(self):
        self._sel_rect = QRect()
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and self.pixmap() and not self.pixmap().isNull():
            self._dragging = True
            self._start = event.position().toPoint()
            self._end = self._start
            self._sel_rect = QRect(self._start, self._end)
            self.update()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging:
            self._end = event.position().toPoint()
            self._sel_rect = QRect(self._start, self._end).normalized()
            self.update()
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._dragging:
            self._dragging = False
            self._end = event.position().toPoint()
            self._sel_rect = QRect(self._start, self._end).normalized()
            self.update()
            self._emit_fractions()
        super().mouseReleaseEvent(event)

    def _emit_fractions(self):
        pm = self.pixmap()
        if not pm or pm.isNull() or self._sel_rect.width() < 10 or self._sel_rect.height() < 8:
            return
        pw, ph = float(pm.width()), float(pm.height())
        # Calcola l'offset del pixmap centrato nella label
        ox = max(0.0, (self.width() - pw) / 2.0)
        oy = max(0.0, (self.height() - ph) / 2.0)

        x1 = max(0.0, min(pw, self._sel_rect.left() - ox))
        y1 = max(0.0, min(ph, self._sel_rect.top() - oy))
        x2 = max(0.0, min(pw, self._sel_rect.right() - ox))
        y2 = max(0.0, min(ph, self._sel_rect.bottom() - oy))

        if x2 <= x1 or y2 <= y1:
            return

        x_frac = x1 / pw
        w_frac = (x2 - x1) / pw
        h_frac = (y2 - y1) / ph
        # Asse Y misurato dal bordo inferiore della pagina verso il basso del box
        y_bottom_frac = (ph - y2) / ph

        self.selection_changed.emit((
            round(x_frac, 4),
            round(y_bottom_frac, 4),
            round(w_frac, 4),
            round(h_frac, 4),
        ))

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self._sel_rect.isNull():
            painter = QPainter(self)
            painter.setPen(QPen(QColor("#3daee9"), 2.0, Qt.SolidLine))
            painter.setBrush(QColor(61, 174, 233, 55))
            painter.drawRect(self._sel_rect)

class PdfSignaturePickerDialog(QDialog):
    def __init__(self, pdf_path: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Posiziona Firma Grafica PAdES")
        self.resize(680, 760)

        self.doc = QPdfDocument(self)
        self.doc.load(pdf_path)

        self.selected_page = 0
        self.selected_coords = (0.05, 0.05, 0.30, 0.08)

        self._setup_ui()
        self._render_page(0)

    def _setup_ui(self):
        root = QVBoxLayout(self)

        hint = QLabel("Trascina con il mouse sulla pagina del PDF per disegnare il riquadro della firma.")
        hint.setStyleSheet("font-weight: bold; padding: 4px;")
        root.addWidget(hint)

        # Barra navigazione pagine
        nav = QHBoxLayout()
        self.btn_prev = QPushButton("← Pagina precedente")
        self.btn_prev.clicked.connect(lambda: self._render_page(self.selected_page - 1))

        self.lbl_page = QLabel("Pagina 1 / 1")
        self.lbl_page.setAlignment(Qt.AlignCenter)

        self.btn_next = QPushButton("Pagina successiva →")
        self.btn_next.clicked.connect(lambda: self._render_page(self.selected_page + 1))

        nav.addWidget(self.btn_prev)
        nav.addWidget(self.lbl_page, 1)
        nav.addWidget(self.btn_next)
        root.addLayout(nav)

        # Area anteprima pagina
        self.canvas = _PdfPageCanvas()
        self.canvas.selection_changed.connect(self._on_selection)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.canvas)
        root.addWidget(scroll, 1)

        self.lbl_coords = QLabel("Coordinate (frazioni PDF): x=0.05, y=0.05, w=0.30, h=0.08")
        root.addWidget(self.lbl_coords)

        # Conferma / Annulla
        btns = QHBoxLayout()
        btn_cancel = QPushButton("Annulla")
        btn_cancel.clicked.connect(self.reject)
        btn_ok = QPushButton("Conferma Posizione")
        btn_ok.setObjectName("primaryBtn")
        btn_ok.clicked.connect(self.accept)
        btns.addStretch()
        btns.addWidget(btn_cancel)
        btns.addWidget(btn_ok)
        root.addLayout(btns)

    def _render_page(self, page_idx: int):
        total = self.doc.pageCount()
        if total <= 0:
            return
        self.selected_page = max(0, min(total - 1, page_idx))
        self.lbl_page.setText(f"Pagina {self.selected_page + 1} di {total}")
        self.btn_prev.setEnabled(self.selected_page > 0)
        self.btn_next.setEnabled(self.selected_page < total - 1)

        pt_size = self.doc.pagePointSize(self.selected_page)
        target_w = 560
        scale = target_w / max(1.0, pt_size.width())
        img_size = QSize(int(pt_size.width() * scale), int(pt_size.height() * scale))

        image = self.doc.render(self.selected_page, img_size)
        self.canvas.setPixmap(QPixmap.fromImage(image))
        self.canvas.clear_selection()

    def _on_selection(self, coords: tuple):
        self.selected_coords = coords
        x, y, w, h = coords
        self.lbl_coords.setText(f"Coordinate selezionate: Pagina {self.selected_page + 1} | x={x}, y={y}, w={w}, h={h}")
