import keyring
from keyring.errors import KeyringError, PasswordDeleteError
from PySide6.QtCore import QSettings

from ciekit.app_info import APP_ID

DEFAULT_TSA_URL = "https://freetsa.org/tsr"

# Chiavi salvate nel portachiavi (Secret Service), mai in chiaro su disco.
_SECRET_KEYS = ("tsa/password", "proxy/auth")


class AppSettings:
    def __init__(self):
        self._s = QSettings("CIEKit", "ciekit")
        self._migrate_plaintext_secrets()

    def _migrate_plaintext_secrets(self):
        """Sposta nel portachiavi i segreti salvati in chiaro dalle versioni <= 0.2.2."""
        for key in _SECRET_KEYS:
            legacy = self._s.value(key)
            if legacy is None:
                continue
            try:
                self._set_secret(key, str(legacy))
            except KeyringError:
                continue  # resta leggibile da _get_secret finché il portachiavi non è disponibile
            self._s.remove(key)

    def _get_secret(self, key: str) -> str:
        try:
            value = keyring.get_password(APP_ID, key)
        except KeyringError:
            value = None
        if value is None:
            return str(self._s.value(key, ""))
        return value

    @staticmethod
    def _set_secret(key: str, value: str):
        """Solleva KeyringError se il portachiavi non è disponibile."""
        if value:
            keyring.set_password(APP_ID, key, value)
            return
        try:
            keyring.delete_password(APP_ID, key)
        except PasswordDeleteError:
            pass

    @property
    def tsa_url(self) -> str:
        return str(self._s.value("tsa/url", DEFAULT_TSA_URL))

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
        return self._get_secret("tsa/password")

    @tsa_password.setter
    def tsa_password(self, val: str):
        self._set_secret("tsa/password", val)
        self._s.remove("tsa/password")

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
        return self._get_secret("proxy/auth")

    @proxy_auth.setter
    def proxy_auth(self, val: str):
        self._set_secret("proxy/auth", val.strip())
        self._s.remove("proxy/auth")
