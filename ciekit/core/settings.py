from PySide6.QtCore import QSettings

class AppSettings:
    def __init__(self):
        self._s = QSettings("CIEKit", "ciekit")

    @property
    def tsa_url(self) -> str:
        return str(self._s.value("tsa/url", "https://freetsa.org"))

    @tsa_url.setter
    def tsa_url(self, val: str):
        self._s.setValue("tsa/url", val.strip())

    @property
    def tsa_username(self) -> str:
        return str(self._s.value("tsa/username", ""))

    @tsa_username.setter
    def tsa_username(self, val: str):
        self._s.setValue("tsa/username", val.strip())

    @property
    def tsa_password(self) -> str:
        return str(self._s.value("tsa/password", ""))

    @tsa_password.setter
    def tsa_password(self, val: str):
        self._s.setValue("tsa/password", val)

    @property
    def proxy_enabled(self) -> bool:
        return str(self._s.value("proxy/enabled", "false")).lower() == "true"

    @proxy_enabled.setter
    def proxy_enabled(self, val: bool):
        self._s.setValue("proxy/enabled", "true" if val else "false")

    @property
    def proxy_addr(self) -> str:
        return str(self._s.value("proxy/addr", ""))

    @proxy_addr.setter
    def proxy_addr(self, val: str):
        self._s.setValue("proxy/addr", val.strip())

    @property
    def proxy_port(self) -> int:
        return int(self._s.value("proxy/port", 8080))

    @proxy_port.setter
    def proxy_port(self, val: int):
        self._s.setValue("proxy/port", int(val))

    @property
    def proxy_auth(self) -> str:
        return str(self._s.value("proxy/auth", ""))

    @proxy_auth.setter
    def proxy_auth(self, val: str):
        self._s.setValue("proxy/auth", val.strip())
