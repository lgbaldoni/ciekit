from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from opencie_pkcs11 import cie
from opencie_pkcs11.pkcs11 import PKCS11Error

@dataclass
class SignatureDetail:
    index: int
    holder: str
    signing_time: str
    issuer: str
    is_sign_valid: bool
    is_cert_valid: bool
    revocation_status: int

class SignService:
    def sign_document(
        self,
        in_file: str,
        out_file: str,
        sig_type: str,
        pin: str,
        pan: str,
        page: int = 0,
        x: float = 0.0,
        y: float = 0.0,
        w: float = 0.0,
        h: float = 0.0,
        image_data: bytes | None = None,
        on_progress: Optional[Callable[[int, str], None]] = None,
    ) -> str:
        """
        Firma un documento con la CIE.
        sig_type: 'CAdES' (.p7m), 'PAdES' (.pdf), 'XAdES' (.xml)
        """
        if not Path(in_file).is_file():
            raise FileNotFoundError(f"File non trovato: {in_file}")
        if not pin.isdigit() or len(pin) != 8:
            raise ValueError("Il PIN della CIE deve essere di 8 cifre.")
        if not pan:
            raise ValueError("Seleziona una CIE abbinata prima di firmare.")

        def _prog_cb(pct: int, msg: str):
            if on_progress:
                on_progress(pct, msg)

        try:
            cie.sign(
                in_file=in_file,
                sig_type=sig_type,
                pin=pin,
                pan=pan,
                page=page,
                x=x,
                y=y,
                w=w,
                h=h,
                image_data=image_data,
                out_file=out_file,
                progress=_prog_cb if on_progress else None,
            )
            return out_file
        except PKCS11Error as exc:
            attempts = getattr(exc, "attempts", None)
            if attempts is not None:
                raise RuntimeError(f"PIN errato. Tentativi rimasti: {attempts}") from exc
            raise RuntimeError(f"Errore durante la firma ({sig_type}): {exc}") from exc

    def apply_timestamp(
        self,
        in_file: str,
        tsa_url: str,
        out_token_path: str = "",
        tsa_username: str | None = None,
        tsa_password: str | None = None,
        on_progress: Optional[Callable[[int, str], None]] = None,
    ) -> str:
        """Applica una marca temporale RFC 3161 (es. http://freetsa.org)."""
        if not Path(in_file).is_file():
            raise FileNotFoundError(f"File non trovato: {in_file}")
        if not tsa_url.strip():
            raise ValueError("Inserisci l'URL del server TSA (es. http://freetsa.org).")

        def _prog_cb(pct: int, msg: str):
            if on_progress:
                on_progress(pct, msg)

        try:
            cie.timestamp(
                in_file=in_file,
                tsa_url=tsa_url.strip(),
                tsa_username=tsa_username or None,
                tsa_password=tsa_password or None,
                out_token_path=out_token_path,
                progress=_prog_cb if on_progress else None,
            )
            return out_token_path or in_file
        except PKCS11Error as exc:
            raise RuntimeError(f"Errore marcatura temporale: {exc}") from exc

    def verify_document(
        self,
        in_file: str,
        proxy_addr: str | None = None,
        proxy_port: int = 0,
        usr_pass: str | None = None,
    ) -> list[SignatureDetail]:
        """
        Verifica le firme digitali presenti nel file (PAdES, CAdES, XAdES)
        e controlla la catena di certificazione e revoca (OCSP/CRL).
        """
        if not Path(in_file).is_file():
            raise FileNotFoundError(f"File non trovato: {in_file}")

        try:
            rv = cie.verify(
                in_file=in_file,
                proxy_addr=proxy_addr or None,
                proxy_port=proxy_port if proxy_addr else 0,
                usr_pass=usr_pass or None,
            )
            count = cie.get_sign_count()
            if rv != count:
                raise RuntimeError(f"Verifica fallita (codice {rv}).")

            results: list[SignatureDetail] = []
            for idx in range(count):
                info = cie.get_verify_info(idx)
                holder = f"{info.name} {info.surname}".strip() or info.cn or "Firmatario sconosciuto"
                results.append(
                    SignatureDetail(
                        index=idx + 1,
                        holder=holder,
                        signing_time=info.signing_time or "N/D",
                        issuer=info.cadn or "N/D",
                        is_sign_valid=bool(info.is_sign_valid),
                        is_cert_valid=bool(info.is_cert_valid),
                        revocation_status=int(info.cert_revoc_status),
                    )
                )
            return results
        except PKCS11Error as exc:
            raise RuntimeError(f"Errore durante la verifica: {exc}") from exc

    def extract_p7m(self, in_file: str, out_file: str) -> str:
        """Estrae il documento originale da una busta firmata .p7m."""
        if not Path(in_file).is_file():
            raise FileNotFoundError(f"File non trovato: {in_file}")
        try:
            cie.extract_p7m(in_file=in_file, out_file=out_file)
            return out_file
        except PKCS11Error as exc:
            raise RuntimeError(f"Errore estrazione .p7m: {exc}") from exc
