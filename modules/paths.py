from pathlib import Path
import os
try:
    import tomllib
except ImportError:
    import tomli as tomllib

BASE = Path(__file__).resolve().parents[1]
WEB = BASE / "publicaciones"
DOC = WEB / "docs"
KEY = BASE / "keys/autor.key"
CONFIG = tomllib.loads((BASE / "config.toml").read_text())
local = BASE / "config.local.toml"
if local.exists():
    for section, data in tomllib.loads(local.read_text()).items():
        CONFIG.setdefault(section, {}).update(data)
GH = CONFIG["github"]
PROXY = CONFIG["tor"]["proxy"]
URL = f"https://{GH['usuario']}.github.io/publicaciones/"
REMOTE = f"https://github.com/{GH['usuario']}/publicaciones.git"


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data if isinstance(data, bytes) else data.encode())
    os.replace(tmp, path)


def lines(name):
    return list(dict.fromkeys(s.split("#")[0].strip() for s in
        (BASE / name).read_text().splitlines() if s.split("#")[0].strip()))
