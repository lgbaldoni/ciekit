from pathlib import Path
from PySide6.QtCore import Qt, QByteArray
from PySide6.QtSvgWidgets import QSvgWidget
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame
)

CIE_LOGO_SVG = """<svg xmlns="http://w3.org" viewBox="0 0 160 104" width="160" height="104">
  <defs>
    <linearGradient id="cieBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#e8f4fc"/>
      <stop offset="55%" stop-color="#cbe5f6"/>
      <stop offset="100%" stop-color="#a9d3f0"/>
    </linearGradient>
  </defs>
  <rect x="3" y="3" width="154" height="98" rx="9" fill="url(#cieBg)" stroke="#2471a3" stroke-width="2.5"/>
  <rect x="12" y="10" width="6" height="11" rx="1" fill="#009246"/>
  <rect x="18" y="10" width="6" height="11" rx="1" fill="#ffffff"/>
  <rect x="24" y="10" width="6" height="11" rx="1" fill="#ce2b37"/>
  <text x="35" y="15" font-family="Sans-Serif" font-size="5.2" font-weight="bold" fill="#154360">REPUBBLICA ITALIANA</text>
  <text x="35" y="21" font-family="Sans-Serif" font-size="4.4" font-weight="bold" fill="#1f618d">CARTA D'IDENTITÀ ELETTRONICA</text>
  <text x="148" y="16" text-anchor="end" font-family="Monospace" font-size="5.5" font-weight="bold" fill="#154360">CA00000AA</text>
  <circle cx="132" cy="48" r="14" fill="none" stroke="#5dade2" stroke-width="1" stroke-dasharray="2,2"/>
  <circle cx="132" cy="48" r="9" fill="none" stroke="#3498db" stroke-width="0.9"/>
  <rect x="12" y="28" width="28" height="35" rx="3" fill="#d6eaf8" stroke="#5499c7" stroke-width="1.2"/>
  <circle cx="26" cy="40" r="6" fill="#7fb3d5"/>
  <path d="M16 59 c0 -6 20 -6 20 0" fill="#7fb3d5"/>
  <rect x="46" y="31" width="64" height="4.5" rx="2" fill="#2874a6" opacity="0.75"/>
  <rect x="46" y="39" width="54" height="4" rx="2" fill="#2874a6" opacity="0.55"/>
  <rect x="46" y="46" width="58" height="4" rx="2" fill="#2874a6" opacity="0.55"/>
  <rect x="46" y="54" width="68" height="4" rx="2" fill="#2874a6" opacity="0.45"/>
  <g transform="translate(136, 70)" stroke="#1f618d" stroke-width="1.6" fill="none" stroke-linecap="round">
    <path d="M0 4 a5 5 0 0 1 0 6"/>
    <path d="M3 2 a8 8 0 0 1 0 10"/>
    <path d="M6 0 a11 11 0 0 1 0 14"/>
  </g>
  <rect x="10" y="70" width="118" height="23" rx="2.5" fill="#ffffff" opacity="0.78"/>
  <text x="14" y="77" font-family="Monospace" font-size="4.6" fill="#2c3e50">C&lt;ITACA00000AA0&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;</text>
  <text x="14" y="83.5" font-family="Monospace" font-size="4.6" fill="#2c3e50">8001010M3001015ITA&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;6</text>
  <text x="14" y="90" font-family="Monospace" font-size="4.6" fill="#2c3e50">ROSSI&lt;&lt;MARIO&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;&lt;</text>
</svg>"""

class HomeWidget(QWidget):
    def __init__(self, on_navigate):
        super().__init__()
        self.on_navigate = on_navigate
        self._setup_ui()

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setAlignment(Qt.AlignCenter)
        root.setSpacing(16)

        logo = QSvgWidget()
        svg_file = Path("/usr/share/icons/hicolor/scalable/apps/io.github.lgbaldoni.opencie.svg")
        if svg_file.is_file():
            logo.load(str(svg_file))
        else:
            logo.load(QByteArray(CIE_LOGO_SVG.encode("utf-8")))
        logo.setFixedSize(192, 125)

        logo_row = QHBoxLayout()
        logo_row.addStretch()
        logo_row.addWidget(logo)
        logo_row.addStretch()
        root.addLayout(logo_row)

        title = QLabel("CIEKit")
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet("font-size: 20pt; font-weight: bold;")
        root.addWidget(title)

        subtitle = QLabel(
            "Gestione della Carta d'Identità Elettronica (CIE 3.0),\n"
            "Firma Digitale (CAdES, PAdES, XAdES), Marca Temporale e Verifica Certificati."
        )
        subtitle.setAlignment(Qt.AlignCenter)
        subtitle.setStyleSheet("color: palette(placeholder-text); font-size: 10.5pt;")
        root.addWidget(subtitle)

        line = QFrame()
        line.setFrameShape(QFrame.HLine)
        line.setFrameShadow(QFrame.Sunken)
        line.setMaximumWidth(460)
        line_row = QHBoxLayout()
        line_row.addStretch()
        line_row.addWidget(line, 1)
        line_row.addStretch()
        root.addLayout(line_row)

        cards_row = QHBoxLayout()
        cards_row.setSpacing(12)

        btn_cie = QPushButton("Gestione CIE\n(Abbinamento e PIN)")
        btn_cie.setMinimumSize(180, 64)
        btn_cie.clicked.connect(lambda: self.on_navigate(1))

        btn_sign = QPushButton("Firma Digitale\n(PAdES / CAdES / XAdES)")
        btn_sign.setObjectName("primaryBtn")
        btn_sign.setMinimumSize(180, 64)
        btn_sign.clicked.connect(lambda: self.on_navigate(2))

        btn_verify = QPushButton("Verifica ed Estrai\n(Controllo OCSP e .p7m)")
        btn_verify.setMinimumSize(180, 64)
        btn_verify.clicked.connect(lambda: self.on_navigate(3))

        cards_row.addStretch()
        cards_row.addWidget(btn_cie)
        cards_row.addWidget(btn_sign)
        cards_row.addWidget(btn_verify)
        cards_row.addStretch()
        root.addLayout(cards_row)
