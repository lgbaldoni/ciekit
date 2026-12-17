from typing import Callable

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QApplication, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget


class HomeWidget(QWidget):
    def __init__(
        self,
        on_open_cie: Callable[[], None],
        on_open_sign: Callable[[], None],
        on_open_verify: Callable[[], None],
    ):
        super().__init__()
        self._setup_ui(on_open_cie, on_open_sign, on_open_verify)

    def _setup_ui(self, on_open_cie, on_open_sign, on_open_verify):
        root = QVBoxLayout(self)
        root.setAlignment(Qt.AlignCenter)
        root.setSpacing(16)

        logo = QLabel()
        logo.setAlignment(Qt.AlignCenter)
        logo.setPixmap(QApplication.windowIcon().pixmap(QSize(192, 125)))
        root.addWidget(logo)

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
        btn_cie.clicked.connect(on_open_cie)

        btn_sign = QPushButton("Firma Digitale\n(PAdES / CAdES / XAdES)")
        btn_sign.setObjectName("primaryBtn")
        btn_sign.setMinimumSize(180, 64)
        btn_sign.clicked.connect(on_open_sign)

        btn_verify = QPushButton("Verifica ed Estrai\n(Controllo OCSP e .p7m)")
        btn_verify.setMinimumSize(180, 64)
        btn_verify.clicked.connect(on_open_verify)

        cards_row.addStretch()
        cards_row.addWidget(btn_cie)
        cards_row.addWidget(btn_sign)
        cards_row.addWidget(btn_verify)
        cards_row.addStretch()
        root.addLayout(cards_row)
