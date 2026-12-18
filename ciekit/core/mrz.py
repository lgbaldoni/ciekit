from dataclasses import dataclass
from datetime import date

_MRZ_TAG = b"\x5f\x1f"
_TD1_LEN = 90


@dataclass
class MrzData:
    lines: tuple[str, str, str]
    birth_date: str
    expiry_date: str
    sex: str
    nationality: str


def _ber_length(data: bytes, pos: int) -> tuple[int, int]:
    first = data[pos]
    if first < 0x80:
        return first, pos + 1
    n = first & 0x7F
    return int.from_bytes(data[pos + 1:pos + 1 + n], "big"), pos + 1 + n


def extract_mrz(dg1: bytes) -> str:
    """Restituisce la MRZ TD1 (90 caratteri) dal TLV del DG1 (tag 5F1F)."""
    pos = dg1.find(_MRZ_TAG)
    if pos == -1:
        raise ValueError("DG1 senza MRZ (tag 5F1F assente).")
    length, start = _ber_length(dg1, pos + 2)
    mrz = dg1[start:start + length].decode("ascii", errors="replace")
    if len(mrz) != _TD1_LEN:
        raise ValueError(f"MRZ di lunghezza inattesa: {len(mrz)} caratteri.")
    return mrz


def format_yymmdd(raw: str, *, past: bool, today: date | None = None) -> str:
    """YYMMDD -> GG/MM/AAAA. Le date passate (nascita) non cadono nel futuro."""
    if len(raw) != 6 or not raw.isdigit():
        return "-"
    yy, mm, dd = int(raw[:2]), raw[2:4], raw[4:6]
    today = today or date.today()
    century = 1900 if past and yy > today.year % 100 else 2000
    return f"{dd}/{mm}/{century + yy}"


def parse_dg1(dg1: bytes, today: date | None = None) -> MrzData:
    mrz = extract_mrz(dg1)
    line1, line2, line3 = mrz[0:30], mrz[30:60], mrz[60:90]
    return MrzData(
        lines=(line1, line2, line3),
        birth_date=format_yymmdd(line2[0:6], past=True, today=today),
        sex=line2[7] if line2[7] in ("M", "F") else "-",
        expiry_date=format_yymmdd(line2[8:14], past=False, today=today),
        nationality=line2[15:18].replace("<", "") or "-",
    )
