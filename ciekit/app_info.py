from importlib.resources import files

APP_ID = "io.github.lgbaldoni.ciekit"


def bundled_icon_path() -> str:
    """Icona SVG distribuita con il pacchetto Python."""
    return str(files("ciekit") / "resources" / f"{APP_ID}.svg")
