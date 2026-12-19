import re
import datetime
import yaml
from .paths import CONFIG


def slug(value):
    if not isinstance(value, str) or not re.fullmatch('[a-z0-9]+(?:-[a-z0-9]+)*', value):
        raise ValueError("slug obligatorio en minúsculas, números y guiones")
    return value


def body(text):
    return text.split('\n---\n', 1)[-1].strip()


def words(text):
    return len(re.findall(r"\w+", re.sub(r"\]\([^)]*\)", "]", body(text))))


def parse(text):
    if not text.startswith("---\n") or "\n---\n" not in text:
        raise ValueError("Falta la cabecera YAML entre líneas ---")
    try:
        a = yaml.safe_load(text[4:].split("\n---\n", 1)[0])
    except yaml.YAMLError:
        raise ValueError("Cabecera YAML inválida.") from None
    if not isinstance(a, dict):
        raise ValueError("Cabecera vacía o inválida")
    errors = []
    for k in ("title", "banner", "summary"):
        if not isinstance(a.get(k), str) or not a[k].strip():
            errors.append("Falta completar " + k)
    try:
        slug(a.get("slug"))
    except ValueError as e:
        errors.append(str(e))
    if a.get("category") not in list(CONFIG["colores"]):
        errors.append("category debe ser " + ", ".join(CONFIG["colores"]))
    if not isinstance(a.get("tags"), list) or not a["tags"] or not all(
            isinstance(t, str) and t.strip() for t in a["tags"]):
        errors.append("Falta completar tags con una lista de etiquetas")
    try:
        a["date"] = datetime.date.fromisoformat(str(a.get("date"))).isoformat()
    except ValueError:
        errors.append("Completa date con AAAA-MM-DD")
    a["body"] = body(text)
    if not re.search(r"\w", re.sub(r"(?m)^#{1,6} .*", "", a["body"])):
        errors.append("Falta contenido fuera de los encabezados")
    if errors:
        raise ValueError("\n".join(errors))
    return a
