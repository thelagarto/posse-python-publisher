import re
import shutil
import subprocess
from .paths import BASE, CONFIG


def ink_for(color):
    """Elige el texto con mayor contraste según la luminancia relativa."""
    if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        raise ValueError("El color de fondo debe tener formato #RRGGBB.")
    rgb = [v / 255 for v in bytes.fromhex(color[1:])]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in rgb]
    luminance = sum(v * w for v, w in zip(linear, (0.2126, 0.7152, 0.0722)))
    return "black" if (luminance + 0.05) ** 2 > 0.0525 else "white"


def generate(a):
    cmd = shutil.which("magick") or shutil.which("convert")
    if not cmd:
        raise ValueError("Instala ImageMagick")
    color = CONFIG["colores"][a["category"]]
    ink = ink_for(color)
    text = a["banner"].strip().replace("%", "%%")
    if text.startswith("@"):
        raise ValueError("El banner no puede comenzar por @")
    scale = CONFIG["banner"]["escala_texto"]
    if type(scale) is not int or not 1 <= scale <= 100:
        raise ValueError("escala_texto debe ser un entero entre 1 y 100.")
    return subprocess.check_output([cmd, "-background", color, "-fill", ink,
        "-font", str(BASE / "fonts/DejaVuSans-Bold.ttf"), "-gravity", "center",
        "-size", "1080x510", "caption:" + text,
        "-resize", f"{scale}%", "-extent", "1200x630",
        "-strip", "png:-"])
