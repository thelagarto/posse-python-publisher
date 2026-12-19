import json
from .paths import BASE, save


def path(slug):
    return BASE / "state" / (slug + ".json")


def read(p):
    return json.loads(p.read_text()) if p.is_file() else {}


def write(s):
    save(path(s["slug"]), json.dumps(s, ensure_ascii=False, indent=2))
