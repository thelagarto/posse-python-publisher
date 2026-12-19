#!/usr/bin/env bash
set -eu
cd "$(dirname "$(realpath "$0")")"
usuario=$(.venv/bin/python -c 'from modules.paths import GH; print(GH["usuario"])')
[[ $usuario =~ ^[a-zA-Z0-9-]+$ ]] || exit 1
base="https://github.com/$usuario"
if [[ ! -f .git/HEAD ]]; then git init -b main; fi
if ! git remote get-url origin >/dev/null 2>&1; then
    git remote add origin "$base/posse-python-publisher.git"
fi
[[ $(git remote get-url origin) == "$base/posse-python-publisher.git" ]] || { echo "Revisa origin del programa"; exit 1; }
git check-ignore -q keys/autor.key && git check-ignore -q config.local.toml || { echo "Revisa .gitignore"; exit 1; }
if [[ ! -e publicaciones ]]; then git clone "$base/publicaciones.git" publicaciones; fi
[[ -d publicaciones/.git && $(git -C publicaciones remote get-url origin) == "$base/publicaciones.git" ]] || { echo "Revisa el repositorio publicaciones"; exit 1; }
git remote -v
git -C publicaciones remote -v
git -C publicaciones branch --show-current
.venv/bin/python - <<'PY'
import subprocess
from modules.paths import BASE, WEB, GH
if not GH["nombre"] or "@" not in GH["correo"]:
    raise SystemExit("Completa nombre y correo en config.local.toml")
for repo in (BASE, WEB):
    for campo, valor in (("name", GH["nombre"]), ("email", GH["correo"])):
        subprocess.run(["git", "config", "--local", "user." + campo, valor], cwd=repo, check=True)
    print("Identidad Git configurada en", repo)
PY
