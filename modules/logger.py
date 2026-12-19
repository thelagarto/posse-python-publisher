import json
from datetime import datetime
from .paths import BASE


def log(step, slug, **extra):
    path = BASE / "log/log.jsonl"
    path.parent.mkdir(exist_ok=True)
    with path.open("a") as f:
        print(json.dumps(dict(fecha=datetime.now().astimezone().isoformat(),
                              paso=step, articulo=slug, **extra), ensure_ascii=False), file=f)
