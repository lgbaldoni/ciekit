import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMainWindow, QMessageBox, QStyleFactory, QTabWidget

from ciekit.app_info import APP_ID, bundled_icon_path
from ciekit.cli import is_verify_mode, parse_args
from ciekit.core.card_thread import CardWorkerThread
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

        self.card_thread = CardWorkerThread()
        self.card_thread.start()

        self.cie_widget = CIEManagementWidget(self.cie_service, self.card_thread)
        self.sign_widget = SignWidget(self.cie_service, self.sign_service, self.card_thread, self.settings)
        self.verify_widget = VerifyWidget(self.sign_service, self.card_thread, self.settings)
        self.settings_widget = SettingsWidget(self.settings)

        self.main_tabs = QTabWidget()
        self.home_widget = HomeWidget(
            on_open_cie=lambda: self.main_tabs.setCurrentWidget(self.cie_widget),
            on_open_sign=lambda: self.main_tabs.setCurrentWidget(self.sign_widget),
            on_open_verify=lambda: self.main_tabs.setCurrentWidget(self.verify_widget),
        )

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
        paths = [Path(f).expanduser() for f in file_paths]
        valid = [str(p.resolve()) for p in paths if p.is_file()]
        missing = [str(p) for p in paths if not p.is_file()]
        if missing:
            QMessageBox.warning(self, "File non trovati", "File ignorati:\n" + "\n".join(missing))
        if not valid:
            return

        if is_verify_mode(valid, force_mode):
            self.verify_widget.drop_zone.set_file(valid[0])
            self.main_tabs.setCurrentWidget(self.verify_widget)
        else:
            self.sign_widget.drop_zone.set_files(valid)
            self.main_tabs.setCurrentWidget(self.sign_widget)

    def _on_tab_changed(self, index: int):
        if self.main_tabs.widget(index) is self.sign_widget:
            self.sign_widget.refresh_cards()
            self.sign_widget.refresh_tsa_label()

    def closeEvent(self, event):
        if self.card_thread.is_busy():
            QMessageBox.warning(
                self,
                "Operazione in corso",
                "Attendi la fine dell'operazione sulla CIE prima di chiudere CIEKit.",
            )
            event.ignore()
            return
        self.cie_widget.shutdown()
        self.card_thread.stop()
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    # app.arguments() non contiene le opzioni già consumate da Qt (-style, -platform, ...)
    initial_files, force_mode = parse_args(app.arguments()[1:])

    app.setApplicationName("CIEKit")
    app.setDesktopFileName(APP_ID)

    icon = QIcon.fromTheme(APP_ID)
    if icon.isNull():
        icon = QIcon(bundled_icon_path())
    app.setWindowIcon(icon)

    available_styles = [s.lower() for s in QStyleFactory.keys()]
    app.setStyle("Breeze" if "breeze" in available_styles else "Fusion")
    app.setStyleSheet(BREEZE_QSS)

    window = CIEKitMainWindow(initial_files=initial_files, force_mode=force_mode)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
