from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.x509.oid import NameOID
from opencie_pkcs11 import cie
from opencie_pkcs11.cie import WrongCanError
from opencie_pkcs11.pkcs11 import PKCS11Error

from ciekit.core.errors import PinError, describe
from ciekit.core.mrz import parse_dg1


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
    def get_reader_status(self) -> tuple[int, str | None]:
        count = cie.reader_count()
        name = cie.reader_name() if count > 0 else None
        return count, name

    @staticmethod
    def _is_valid_pan_format(value: str) -> bool:
        return len(value) in (12, 16) and all(c in "0123456789abcdefABCDEF" for c in value)

    def list_enrolled_cards(self) -> list[str]:
        """Elenca i PAN abbinati presenti in ~/.CIEPKI ignorando .log e config."""
        ciepki_dir = Path.home() / ".CIEPKI"
        if not ciepki_dir.exists():
            return []
        pans = set()
        for item in ciepki_dir.iterdir():
            if not item.is_file():
                continue
            candidate = item.stem.split("_")[-1]
            if self._is_valid_pan_format(candidate) and cie.is_enabled(candidate):
                pans.add(candidate)
        return sorted(pans)

    def read_chip_dgs(self, secret: str, use_can: bool) -> ChipDGsData:
        """Legge DG1 (MRZ) e DG2 (foto PNG) dal chip con il CAN o, in alternativa, il PIN."""
        if use_can:
            self._validate_digits(secret, 6, "CAN")
        else:
            self._validate_digits(secret, 8, "PIN")
        if cie.reader_count() == 0:
            raise RuntimeError("Nessun lettore PC/SC rilevato.")
        try:
            dg1, dg2 = cie.read_dgs_can(secret) if use_can else cie.read_dgs(secret)
        except WrongCanError as exc:
            raise PinError("Lettura dati chip fallita: CAN errato.") from exc
        except PKCS11Error as exc:
            raise describe("Lettura dati chip fallita", exc) from exc

        mrz = parse_dg1(dg1)
        return ChipDGsData(
            birth_date=mrz.birth_date,
            expiry_date=mrz.expiry_date,
            sex=mrz.sex,
            nationality=mrz.nationality,
            mrz_lines=mrz.lines,
            photo_png=dg2,
        )

    @staticmethod
    def _load_certificate(pan: str) -> x509.Certificate:
        try:
            return x509.load_der_x509_certificate(cie.get_certificate(pan))
        except PKCS11Error as exc:
            raise describe("Lettura certificato fallita", exc) from exc

    def get_card_details(self, pan: str) -> EnrolledCardDetails:
        """Estrae i dati anagrafici dal certificato X.509 della carta."""
        cert = self._load_certificate(pan)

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

        # Il numero della tessera (es. CA00000AA) è in SERIAL_NUMBER dopo IDCIT-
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
            serial_number=f"{cert.serial_number:X}",
        )

    def export_certificate(self, pan: str, out_path: str) -> str:
        cert = self._load_certificate(pan)
        encoding = serialization.Encoding.PEM if out_path.lower().endswith(".pem") else serialization.Encoding.DER
        Path(out_path).write_bytes(cert.public_bytes(encoding))
        return out_path

    def enroll_card(
        self,
        pin: str,
        on_progress: Optional[Callable[[int, str], None]] = None,
    ) -> str:
        """Abbina la CIE appoggiata sul lettore e restituisce il PAN."""
        self._validate_digits(pin, 8, "PIN")
        if cie.reader_count() == 0:
            raise RuntimeError("Nessun lettore PC/SC rilevato.")

        enrolled_pan: list[str] = []
        try:
            cie.enable(
                "",
                pin,
                progress=on_progress,
                completed=lambda pan, _name, _serial: enrolled_pan.append(pan),
            )
        except PKCS11Error as exc:
            raise describe("Abbinamento fallito", exc) from exc
        return enrolled_pan[0] if enrolled_pan else ""

    def unenroll_card(self, pan: str) -> None:
        try:
            cie.disable(pan)
        except PKCS11Error as exc:
            raise describe("Rimozione abbinamento fallita", exc) from exc

    def change_pin(self, current_pin: str, new_pin: str) -> int:
        self._validate_digits(current_pin, 8, "PIN attuale")
        self._validate_digits(new_pin, 8, "Nuovo PIN")
        if current_pin == new_pin:
            raise ValueError("Il nuovo PIN deve essere diverso da quello attuale.")
        try:
            return cie.change_pin(current_pin, new_pin)
        except PKCS11Error as exc:
            raise describe("Cambio PIN fallito", exc) from exc

    def unblock_pin(self, puk: str, new_pin: str) -> int:
        self._validate_digits(puk, 8, "PUK")
        self._validate_digits(new_pin, 8, "Nuovo PIN")
        try:
            return cie.unblock_pin(puk, new_pin)
        except PKCS11Error as exc:
            raise describe("Sblocco PIN fallito", exc, code_label="PUK") from exc

    @staticmethod
    def _validate_digits(value: str, length: int, label: str):
        if not value.isdigit() or len(value) != length:
            raise ValueError(f"Il {label} deve essere composto da {length} cifre.")
