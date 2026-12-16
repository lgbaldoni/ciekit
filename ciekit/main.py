import argparse
import sys
from pathlib import Path
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMainWindow, QStyleFactory, QTabWidget
from ciekit.core.cie_service import CIEService
from ciekit.core.settings import AppSettings
from ciekit.core.sign_service import SignService
from ciekit.ui.cie_management_tab import CIEManagementWidget
from ciekit.ui.home_tab import HomeWidget
from ciekit.ui.settings_tab import SettingsWidget
from ciekit.ui.sign_tab import SignWidget
from ciekit.ui.theme import BREEZE_QSS
from ciekit.ui.verify_tab import VerifyWidget

class CIEKitMainWindow(QMainWindow):
    def __init__(self, initial_files: list[str] | None = None, force_mode: str | None = None):
        super().__init__()
        self.setWindowTitle("CIEKit - Carta d'Identità Elettronica")
        self.resize(840, 580)

        self.settings = AppSettings()
        self.cie_service = CIEService()
        self.sign_service = SignService()

        self.cie_widget = CIEManagementWidget(self.cie_service)
        shared_thread = self.cie_widget.card_thread

        self.sign_widget = SignWidget(self.cie_service, self.sign_service, shared_thread, self.settings)
        self.verify_widget = VerifyWidget(self.sign_service, shared_thread, self.settings)
        self.settings_widget = SettingsWidget(self.settings)

        self.main_tabs = QTabWidget()
        self.home_widget = HomeWidget(on_navigate=self.main_tabs.setCurrentIndex)

        self.main_tabs.addTab(self.home_widget, "Home")
        self.main_tabs.addTab(self.cie_widget, "Gestione CIE")
        self.main_tabs.addTab(self.sign_widget, "Firma Digitale")
        self.main_tabs.addTab(self.verify_widget, "Verifica / Estrai")
        self.main_tabs.addTab(self.settings_widget, "Impostazioni")
        self.main_tabs.currentChanged.connect(self._on_tab_changed)

        self.setCentralWidget(self.main_tabs)

        if initial_files:
            self._open_initial_files(initial_files, force_mode)

    def _open_initial_files(self, file_paths: list[str], force_mode: str | None):
        valid = [str(Path(f).expanduser().resolve()) for f in file_paths if Path(f).expanduser().is_file()]
        if not valid:
            return

        if len(valid) == 1 and (force_mode == "verify" or (force_mode is None and Path(valid[0]).suffix.lower() == ".p7m")):
            self.verify_widget.drop_zone.set_file(valid[0])
            self.main_tabs.setCurrentIndex(3)
        else:
            self.sign_widget.drop_zone.set_files(valid)
            self.main_tabs.setCurrentIndex(2)

    def _on_tab_changed(self, index: int):
        if index == 2:
            self.sign_widget.refresh_cards()
            self.sign_widget.tsa_url_edit.setText(self.settings.tsa_url)

    def closeEvent(self, event):
        self.cie_widget.closeEvent(event)
        super().closeEvent(event)

def parse_args(argv: list[str]):
    parser = argparse.ArgumentParser(
        prog="ciekit",
        description="Gestione CIE 3.0, Firma Digitale (CAdES, PAdES, XAdES) e Verifica Certificati."
    )
    parser.add_argument(
        "files",
        nargs="*",
        help="Uno o più file da aprire direttamente per la firma (batch) o la verifica."
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--sign",
        action="store_true",
        help="Apre direttamente la scheda Firma Digitale con i file specificati."
    )
    group.add_argument(
        "--verify",
        action="store_true",
        help="Apre direttamente la scheda Verifica / Estrai con il file specificato."
    )
    args, _ = parser.parse_known_args(argv[1:])
    mode = "sign" if args.sign else ("verify" if args.verify else None)
    return args.files, mode

def main():
    initial_files, force_mode = parse_args(sys.argv)

    app = QApplication(sys.argv)
    app.setApplicationName("CIEKit")
    app.setDesktopFileName("io.github.lgbaldoni.org.ciekit")

    icon = QIcon.fromTheme("io.github.lgbaldoni.org.ciekit")
    if icon.isNull():
        local_svg = Path(__file__).resolve().parent.parent / "data" / "io.github.lgbaldoni.org.ciekit.svg"
        if local_svg.is_file():
            icon = QIcon(str(local_svg))
    if not icon.isNull():
        app.setWindowIcon(icon)

    available_styles = [s.lower() for s in QStyleFactory.keys()]
    if "breeze" in available_styles:
        app.setStyle("Breeze")
    else:
        app.setStyle("Fusion")
    app.setStyleSheet(BREEZE_QSS)

    window = CIEKitMainWindow(initial_files=initial_files, force_mode=force_mode)
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
