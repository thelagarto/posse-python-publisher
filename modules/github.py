import re
import subprocess
import time
import requests
from .paths import GH, REMOTE, URL, WEB, BASE
from .stats import update_readme


def git(*args):
    return subprocess.check_output(["git", "-c", "credential.helper=", *args],
                                   cwd=WEB, text=True).strip()


def prepare(resume=False):
    if not re.fullmatch("[a-zA-Z0-9-]+", GH["usuario"]) or "@" not in GH["correo"] or not GH["nombre"]:
        raise ValueError("Completa [github] en config.local.toml")
    if not WEB.exists():
        subprocess.run(["git", "clone", REMOTE, str(WEB)], cwd=BASE, check=True)
    if not (WEB / ".git").is_dir() or git("remote", "get-url", "--push", "origin") != REMOTE:
        raise ValueError("Comprueba el repositorio y la URL HTTPS de publicaciones.")
    if git("branch", "--show-current") != "main":
        raise ValueError("Se requiere la rama main.")
    if not resume and git("status", "--porcelain"):
        raise ValueError("Hay cambios pendientes en publicaciones. Revisa git status.")
    refs = git("ls-remote", "--symref", "origin", "HEAD", "refs/heads/*")
    if refs and "ref: refs/heads/main\tHEAD" not in refs.splitlines():
        raise ValueError("Configura main como rama predeterminada de publicaciones.")
    if refs and not resume:
        git("pull", "--ff-only", "origin", "main")
    if not refs:
        print("Repositorio vacío. El primer push creará main y docs/.")
    git("config", "--local", "user.name", GH["nombre"])
    git("config", "--local", "user.email", GH["correo"])


def push(a):
    update_readme(WEB)
    s = a["slug"]
    paths = ["README.md", f"articles/{s}.md", f"images/{s}.png", f"metadata/{s}.json",
             f"docs/articles/{s}/index.html", f"docs/images/{s}.png",
             "docs/index.html", "docs/css/style.css", "docs/rss.xml", "docs/.nojekyll"]
    git("add", "--", *paths)
    if git("diff", "--cached", "--name-only", "--", *paths):
        git("commit", "-m", "Publicación: " + a["title"], "--", *paths)
    print("Commit:", git("rev-parse", "--short", "HEAD"))
    git("push", "origin", "main")


def verify(slug, rev):
    url = URL + "articles/" + slug + "/"
    for _ in range(18):
        try:
            r = requests.get(url, params={"v": rev}, timeout=10)
            if r.ok and f'name="revision" content="{rev}"' in r.text:
                print("GitHub Pages disponible", url)
                return
        except requests.RequestException:
            pass
        time.sleep(10)
    raise RuntimeError("Pages aún no muestra la revisión. Comprueba main/docs y usa resume.")
