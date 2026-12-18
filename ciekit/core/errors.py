from opencie_pkcs11.pkcs11 import PKCS11Error

# Valori standard PKCS#11
CKR_PIN_INCORRECT = 0xA0
CKR_PIN_LOCKED = 0xA4


class PinError(RuntimeError):
    """PIN/PUK errato o bloccato: l'operazione va interrotta, non ripetuta."""


def describe(prefix: str, exc: PKCS11Error, code_label: str = "PIN") -> RuntimeError:
    """Traduce un PKCS11Error in un'eccezione con messaggio per l'utente."""
    if exc.rv == CKR_PIN_LOCKED:
        return PinError(f"{prefix}: {code_label} bloccato.")
    if exc.rv == CKR_PIN_INCORRECT:
        if exc.attempts == 0:
            return PinError(f"{prefix}: {code_label} bloccato.")
        if exc.attempts is not None:
            return PinError(f"{prefix}: {code_label} errato. Tentativi rimasti: {exc.attempts}")
        return PinError(f"{prefix}: {code_label} errato.")
    return RuntimeError(f"{prefix}: {exc}")
