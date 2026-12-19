import os
import subprocess
from datetime import datetime
from .paths import BASE, CONFIG, save
from .article import words


def new():
    now = datetime.now()
    p = BASE / "drafts" / now.strftime("%Y%m%d-%H%M%S-%f.md")
    template = (BASE / "templates/article.md").read_text()
    template = template.replace("FECHA", str(now.date()), 1)
    save(p, template.replace("CATEGORIAS", ", ".join(CONFIG["colores"]), 1))
    return p


def edit(p):
    cmd = ["nvim"]
    if (BASE / "spell/es.utf-8.spl").is_file():
        cmd += ["-c", "execute 'set runtimepath^=' . fnameescape($POSSE_HOME)",
                "-c", "execute 'setlocal spellfile=' . fnameescape($POSSE_HOME . '/spell/tecnicismos.add')",
                "-c", "setlocal spelllang=es spell"]
    else:
        print("Diccionario español pendiente de instalación.")
    subprocess.run(cmd + [str(p)], env=dict(os.environ, POSSE_HOME=str(BASE)), check=True)
    show(p)


def show(p):
    text = p.read_text()
    print(text, f"\nPalabras: {words(text)}\nBorrador: {p.name}")
