#!/usr/bin/env bash
set -eu
cd "$(dirname "$(realpath "$0")")"
umask 077
mkdir -p keys drafts state log
if [[ ! -e keys/autor.key && ! -L keys/autor.key ]]; then
    (set -C; : >keys/autor.key)
fi
[[ -f keys/autor.key && ! -L keys/autor.key ]] || exit 1
chmod 600 keys/autor.key
if [[ ! -e config.local.toml ]]; then sed '/^\[banner\]/,$d' config.toml > config.local.toml; fi
if [[ ${1:-} == --sistema ]]; then
    if command -v apt-get >/dev/null; then
        sudo apt-get update
        sudo apt-get install -y python3 python3-venv git neovim imagemagick curl
    elif command -v dnf >/dev/null; then
        sudo dnf install -y python3 git neovim ImageMagick curl
    elif command -v pacman >/dev/null; then
        sudo pacman -S --needed python git neovim imagemagick curl
    else echo "Instala Python 3.10+, venv, Git, Neovim, ImageMagick y curl."; exit 1; fi
fi
python3 -m venv .venv
rm -f .venv/lib/python*/site-packages/local-testing.pth
.venv/bin/python -m pip install -r requirements.txt
for ext in spl sug; do
    f=spell/es.utf-8.$ext
    if [[ ! -s $f ]]; then
        curl -fsSL --max-time 90 "https://ftp.nluug.nl/pub/vim/runtime/spell/es.utf-8.$ext" -o "$f.tmp" && mv "$f.tmp" "$f" || echo "No se pudo descargar $f"
    fi
done
./posse.py doctor
