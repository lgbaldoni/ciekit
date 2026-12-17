from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class SignFormat:
    label: str
    lib_type: str  # tipo accettato da cie_sign(): "p7m", "pdf", "xml"
    input_suffix: str | None  # estensione richiesta in ingresso, None = qualsiasi


CADES = SignFormat("CAdES (.p7m)", "p7m", None)
PADES = SignFormat("PAdES (.pdf)", "pdf", ".pdf")
XADES = SignFormat("XAdES (.xml)", "xml", ".xml")
FORMATS = (CADES, PADES, XADES)


def guess_format(paths: list[str]) -> SignFormat:
    suffixes = {Path(p).suffix.lower() for p in paths}
    if suffixes == {".pdf"}:
        return PADES
    if suffixes == {".xml"}:
        return XADES
    return CADES


def unsupported_inputs(paths: list[str], fmt: SignFormat) -> list[str]:
    if fmt.input_suffix is None:
        return []
    return [p for p in paths if Path(p).suffix.lower() != fmt.input_suffix]


def _output_name(src: Path, fmt: SignFormat, n: int) -> str:
    tag = f" ({n})" if n > 1 else ""
    if fmt is CADES:
        return f"{src.stem}{tag}{src.suffix}.p7m"
    return f"{src.stem}_signed{tag}{src.suffix}"


def plan_outputs(files: list[str], fmt: SignFormat, out_dir: Path | None = None) -> list[Path]:
    """Percorsi di uscita, uno per file, senza collisioni tra loro né con gli ingressi."""
    used = {Path(f) for f in files}
    outputs = []
    for f in files:
        src = Path(f)
        target_dir = out_dir or src.parent
        n = 1
        while (candidate := target_dir / _output_name(src, fmt, n)) in used:
            n += 1
        used.add(candidate)
        outputs.append(candidate)
    return outputs
