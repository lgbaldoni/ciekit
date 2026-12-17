import argparse


def parse_args(argv: list[str]) -> tuple[list[str], str | None]:
    """argv senza il nome del programma e senza le opzioni Qt. Restituisce (file, modalità)."""
    parser = argparse.ArgumentParser(
        prog="ciekit",
        description="Gestione CIE 3.0, Firma Digitale (CAdES, PAdES, XAdES) e Verifica Certificati.",
    )
    parser.add_argument(
        "files",
        nargs="*",
        help="Uno o più file da firmare, oppure un file da verificare.",
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--sign",
        action="store_true",
        help="Apre la scheda Firma Digitale anche per un singolo file .p7m.",
    )
    group.add_argument(
        "--verify",
        action="store_true",
        help="Apre la scheda Verifica / Estrai con il file indicato.",
    )
    args = parser.parse_args(argv)
    if args.verify and len(args.files) != 1:
        parser.error("--verify richiede esattamente un file")
    mode = "sign" if args.sign else ("verify" if args.verify else None)
    return args.files, mode


def is_verify_mode(files: list[str], mode: str | None) -> bool:
    if mode is not None:
        return mode == "verify"
    return len(files) == 1 and files[0].lower().endswith(".p7m")
