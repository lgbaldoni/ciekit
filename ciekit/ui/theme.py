BREEZE_QSS = """
QMainWindow, QWidget {
    font-family: "Noto Sans", "Inter", "Sans Serif", sans-serif;
    font-size: 10pt;
}

QTabWidget::pane {
    border: 1px solid palette(mid);
    border-radius: 6px;
    padding: 8px;
    background: palette(window);
}

QTabBar::tab {
    background: palette(button);
    border: 1px solid palette(mid);
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 8px 18px;
    margin-right: 3px;
    font-weight: 500;
}

QTabBar::tab:selected {
    background: palette(window);
    border-top: 3px solid #3daee9;
    font-weight: bold;
}

QTabBar::tab:hover:!selected {
    background: palette(midlight);
}

QGroupBox {
    border: 1px solid palette(mid);
    border-radius: 6px;
    margin-top: 14px;
    padding-top: 12px;
    font-weight: bold;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 12px;
    padding: 0 6px;
}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QListWidget, QTableWidget {
    border: 1px solid palette(mid);
    border-radius: 5px;
    padding: 6px 8px;
    background: palette(base);
    selection-background-color: #3daee9;
    selection-color: #ffffff;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border: 1px solid #3daee9;
}

QPushButton {
    border: 1px solid palette(mid);
    border-radius: 5px;
    padding: 7px 14px;
    background: palette(button);
    font-weight: 500;
}

QPushButton:hover {
    border-color: #3daee9;
    background: palette(midlight);
}

QPushButton:pressed {
    background: #3daee9;
    color: #ffffff;
}

QPushButton#primaryBtn {
    background: #3daee9;
    color: #ffffff;
    border: 1px solid #2980b9;
    font-weight: bold;
}

QPushButton#primaryBtn:hover {
    background: #52b7ec;
}

QProgressBar {
    border: 1px solid palette(mid);
    border-radius: 5px;
    text-align: center;
    height: 18px;
}

QProgressBar::chunk {
    background-color: #3daee9;
    border-radius: 4px;
}
"""

_STATUS_RGB = {
    "neutral": "127, 127, 127",
    "info": "61, 174, 233",
    "ok": "39, 174, 96",
    "warn": "246, 116, 0",
    "error": "218, 68, 83",
}


def status_qss(kind: str) -> str:
    """Stile dei banner di stato, leggibile con tema chiaro e scuro."""
    rgb = _STATUS_RGB[kind]
    return (
        "padding: 8px; border-radius: 5px; font-weight: bold; color: palette(window-text); "
        f"background: rgba({rgb}, 0.18); border: 1px solid rgba({rgb}, 0.6);"
    )
