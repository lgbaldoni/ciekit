from ctypes import byref, c_int
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from cryptography import x509
from cryptography.x509.oid import NameOID
from opencie_pkcs11 import cie
from opencie_pkcs11.pkcs11 import PKCS11Error

@dataclass
class ChipDGsData:
    birth_date: str
    expiry_date: str
    sex: str
    nationality: str
    mrz_lines: tuple[str, str, str]
    photo_png: bytes

@dataclass
class EnrolledCardDetails:
    pan: str
    given_name: str
    surname: str
    full_name: str
    fiscal_code: str
    document_number: str
    issuer: str
    valid_from: str
    valid_until: str
    serial_number: str

class CIEService:
    _PROGRESS_CB_TYPE = cie.lib.cie_enable.argtypes[3]
    _COMPLETED_CB_TYPE = cie.lib.cie_enable.argtypes[4]

    def get_reader_status(self) -> tuple[int, str | None]:
        count = cie.reader_count()
        name = cie.reader_name() if count > 0 else None
        return count, name

    @staticmethod
    def _is_valid_pan_format(value: str) -> bool:
        return len(value) in (12, 16) and all(c in "0123456789abcdefABCDEF" for c in value)

    def list_enrolled_cards(self) -> list[str]:
        """Elenca i PAN validi salvati in ~/.CIEPKI ignorando .log e config."""
        ciepki_dir = Path.home() / ".CIEPKI"
        if not ciepki_dir.exists():
            return []
        pans = set()
        for item in ciepki_dir.iterdir():
            if not item.is_file():
                continue
            stem = item.stem
            candidate = stem.split("_")[-1] if "_" in stem else stem
            if self._is_valid_pan_format(candidate):
                try:
                    if cie.is_enabled(candidate):
                        pans.add(candidate)
                except Exception:
                    pass
        return sorted(pans)

    def read_chip_dgs(self, pin: str) -> ChipDGsData:
        """Legge DG1 (MRZ anagrafica) e DG2 (foto tessera PNG) dal chip tramite PIN."""
        self._validate_pin(pin)
        if cie.reader_count() == 0:
            raise RuntimeError("Nessun lettore PC/SC rilevato.")
        try:
            dg1_bytes, dg2_bytes = cie.read_dgs(pin)
        except PKCS11Error as exc:
            raise RuntimeError(self._format_pkcs11_error("Lettura dati chip fallita", exc)) from exc

        # Estrae i caratteri ASCII stampabili dal DG1 (MRZ TD1: 3 righe da 30 caratteri)
        ascii_chars = "".join(chr(b) for b in dg1_bytes if 32 <= b <= 126)
        mrz_start = ascii_chars.find("C<")
        mrz = ascii_chars[mrz_start:mrz_start + 90] if mrz_start != -1 else ascii_chars[-90:]
        mrz = mrz.ljust(90, "<")

        line1, line2, line3 = mrz[0:30], mrz[30:60], mrz[60:90]

        def _fmt_yymmdd(raw: str, is_expiry: bool = False) -> str:
            if len(raw) != 6 or not raw.isdigit():
                return "-"
            yy, mm, dd = int(raw[0:2]), raw[2:4], raw[4:6]
            century = 2000 if (is_expiry or yy <= 30) else 1900
            return f"{dd}/{mm}/{century + yy}"

        birth_date = _fmt_yymmdd(line2[0:6], is_expiry=False)
        sex = line2[7] if line2[7] in ("M", "F") else "-"
        expiry_date = _fmt_yymmdd(line2[8:14], is_expiry=True)
        nationality = line2[15:18].replace("<", "") or "ITA"

        return ChipDGsData(
            birth_date=birth_date,
            expiry_date=expiry_date,
            sex=sex,
            nationality=nationality,
            mrz_lines=(line1, line2, line3),
            photo_png=bytes(dg2_bytes),
        )

    def get_signature_count(self) -> int:
        try:
            return int(cie.get_sign_count())
        except Exception:
            return 0

    def get_card_details(self, pan: str) -> EnrolledCardDetails:
        """Legge il certificato DER dalla cache/carta ed estrae i dati X.509."""
        cert_der = cie.get_certificate(pan)
        if len(cert_der) >= 4 and cert_der[0] == 0x30 and cert_der[1] == 0x82:
            der_len = 4 + int.from_bytes(cert_der[2:4], "big")
            cert_der = cert_der[:der_len]
        cert = x509.load_der_x509_certificate(cert_der)

        def _get_attr(oid) -> str:
            attrs = cert.subject.get_attributes_for_oid(oid)
            return str(attrs[0].value) if attrs else ""

        given_name = _get_attr(NameOID.GIVEN_NAME)
        surname = _get_attr(NameOID.SURNAME)
        cn = _get_attr(NameOID.COMMON_NAME)
        full_name = f"{given_name} {surname}".strip() or cn or "N/D"

        # Il Codice Fiscale è nei primi 16 caratteri del CN (eventualmente dopo TINIT-)
        clean_cn = cn.replace("TINIT-", "").strip()
        cf_token = clean_cn.split("/")[0].split(" ")[0].strip()
        fiscal_code = cf_token[:16] if len(cf_token) >= 16 else (cf_token or "N/D")

        # Il numero fisico della tessera CIE (es. CA00000AA) è in SERIAL_NUMBER dopo IDCIT-
        raw_doc = _get_attr(NameOID.SERIAL_NUMBER)
        document_number = raw_doc.replace("IDCIT-", "").strip() if raw_doc else pan

        issuer_cn = cert.issuer.get_attributes_for_oid(NameOID.COMMON_NAME)
        issuer = str(issuer_cn[0].value) if issuer_cn else cert.issuer.rfc4514_string()

        return EnrolledCardDetails(
            pan=pan,
            given_name=given_name or "N/D",
            surname=surname or "N/D",
            full_name=full_name,
            fiscal_code=fiscal_code,
            document_number=document_number,
            issuer=issuer,
            valid_from=cert.not_valid_before_utc.strftime("%d/%m/%Y"),
            valid_until=cert.not_valid_after_utc.strftime("%d/%m/%Y"),
            serial_number=hex(cert.serial_number).upper()[2:],
        )

    def export_certificate(self, pan: str, out_path: str) -> str:
        from cryptography.hazmat.primitives import serialization
        cert_der = cie.get_certificate(pan)
        if len(cert_der) >= 4 and cert_der[0] == 0x30 and cert_der[1] == 0x82:
            der_len = 4 + int.from_bytes(cert_der[2:4], "big")
            cert_der = cert_der[:der_len]
        cert = x509.load_der_x509_certificate(cert_der)
        if out_path.lower().endswith(".pem"):
            data = cert.public_bytes(serialization.Encoding.PEM)
        else:
            data = cert.public_bytes(serialization.Encoding.DER)
        Path(out_path).write_bytes(data)
        return out_path

    def export_certificate(self, pan: str, out_path: str) -> str:
        from cryptography.hazmat.primitives import serialization
        cert_der = cie.get_certificate(pan)
        if len(cert_der) >= 4 and cert_der[0] == 0x30 and cert_der[1] == 0x82:
            der_len = 4 + int.from_bytes(cert_der[2:4], "big")
            cert_der = cert_der[:der_len]
        cert = x509.load_der_x509_certificate(cert_der)
        if out_path.lower().endswith(".pem"):
            data = cert.public_bytes(serialization.Encoding.PEM)
        else:
            data = cert.public_bytes(serialization.Encoding.DER)
        Path(out_path).write_bytes(data)
        return out_path

    def export_certificate(self, pan: str, out_path: str) -> str:
        from cryptography.hazmat.primitives import serialization
        cert_der = cie.get_certificate(pan)
        if len(cert_der) >= 4 and cert_der[0] == 0x30 and cert_der[1] == 0x82:
            der_len = 4 + int.from_bytes(cert_der[2:4], "big")
            cert_der = cert_der[:der_len]
        cert = x509.load_der_x509_certificate(cert_der)
        if out_path.lower().endswith(".pem"):
            data = cert.public_bytes(serialization.Encoding.PEM)
        else:
            data = cert.public_bytes(serialization.Encoding.DER)
        Path(out_path).write_bytes(data)
        return out_path

    def enroll_card(
        self,
        pin: str,
        on_progress: Optional[Callable[[int, str], None]] = None
    ) -> str:
        """
        Abbina la CIE appoggiata sul lettore passando pan="" e riportando
        l'avanzamento (0-100) tramite on_progress.
        """
        self._validate_pin(pin)
        if cie.reader_count() == 0:
            raise RuntimeError("Nessun lettore PC/SC rilevato.")

        completed_info: list[str] = []

        def on_prog(pct, msg_bytes):
            if on_progress:
                msg = msg_bytes.decode("utf-8", errors="ignore") if msg_bytes else ""
                on_progress(int(pct), msg)
            return 0

        def on_comp(pan_bytes, name_bytes, serial_bytes):
            pan_str = pan_bytes.decode("utf-8", errors="ignore") if pan_bytes else ""
            name_str = name_bytes.decode("utf-8", errors="ignore") if name_bytes else ""
            serial_str = serial_bytes.decode("utf-8", errors="ignore") if serial_bytes else ""
            completed_info.extend([pan_str, name_str, serial_str])
            return 0

        cb_prog = self._PROGRESS_CB_TYPE(on_prog)
        cb_comp = self._COMPLETED_CB_TYPE(on_comp)

        attempts = c_int(0)
        rv = cie.lib.cie_enable(
            b"",
            pin.encode("utf-8"),
            byref(attempts),
            cb_prog,
            cb_comp,
        )
        if rv != 0:
            if attempts.value > 0:
                raise RuntimeError(f"PIN errato. Tentativi rimasti: {attempts.value}")
            err_msg = cie.last_error() if hasattr(cie, "last_error") else f"codice {rv}"
            raise RuntimeError(f"Abbinamento fallito: {err_msg}")

        return completed_info[0] if completed_info else ""

    def unenroll_card(self, pan: str) -> None:
        clean_pan = pan.split(" ")[0].strip()
        try:
            cie.disable(clean_pan)
        except PKCS11Error as exc:
            raise RuntimeError(self._format_pkcs11_error("Rimozione abbinamento fallita", exc)) from exc

    def change_pin(self, current_pin: str, new_pin: str) -> int:
        self._validate_pin(current_pin, "PIN attuale")
        self._validate_pin(new_pin, "Nuovo PIN")
        if current_pin == new_pin:
            raise ValueError("Il nuovo PIN deve essere diverso da quello attuale.")
        try:
            return cie.change_pin(current_pin, new_pin)
        except PKCS11Error as exc:
            raise RuntimeError(self._format_pkcs11_error("Cambio PIN fallito", exc)) from exc

    def unblock_pin(self, puk: str, new_pin: str) -> int:
        self._validate_puk(puk)
        self._validate_pin(new_pin, "Nuovo PIN")
        try:
            return cie.unblock_pin(puk, new_pin)
        except PKCS11Error as exc:
            raise RuntimeError(self._format_pkcs11_error("Sblocco PUK fallito", exc)) from exc

    @staticmethod
    def _format_pkcs11_error(prefix: str, exc: PKCS11Error) -> str:
        attempts = getattr(exc, "attempts", None)
        if attempts is not None:
            return f"{prefix}: codice errato. Tentativi rimasti: {attempts}"
        return f"{prefix}: {exc}"

    @staticmethod
    def _validate_pin(pin: str, label: str = "PIN"):
        if not pin.isdigit() or len(pin) != 8:
            raise ValueError(f"Il {label} deve essere composto da 8 cifre.")

    @staticmethod
    def _validate_puk(puk: str):
        if not puk.isdigit() or len(puk) != 8:
            raise ValueError("Il PUK deve essere composto da 8 cifre.")
