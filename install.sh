#!/usr/bin/env bash
set -eu
cd "$(dirname "$(realpath "$0")")"
umask 077
descargar_spell() {
    local archivo="spell/es.utf-8.$1" firma="$2" servidor temporal
    if [[ -s $archivo ]] && [[ $(head -c "${#firma}" "$archivo") == "$firma" ]]; then
        return 0
    fi
    temporal=$(mktemp "spell/.descarga.XXXXXX") || return 1
    for servidor in https://ftp.nluug.nl/pub/vim/runtime/spell https://ftp.vim.org/pub/vim/runtime/spell; do
        if curl -fsSL --proto '=https' --max-time 60 "$servidor/${archivo##*/}" -o "$temporal" &&
           [[ $(head -c "${#firma}" "$temporal") == "$firma" ]]; then
            mv "$temporal" "$archivo" || return 1
            return 0
        fi
    done
    rm -f "$temporal"
    return 1
}

instalar_diccionario() {
    mkdir -p spell || return 1
    if ! descargar_spell spl VIMspell; then
        echo "No se pudo instalar el diccionario español. Comprueba curl y la conexión." >&2
        return 1
    fi
    echo "[OK] Diccionario español en spell/es.utf-8.spl"
    descargar_spell sug VIMsug || echo "Aviso: no se pudo instalar el índice opcional de sugerencias." >&2
    if [[ -s spell/tecnicismos.add ]] && command -v nvim >/dev/null; then
        nvim --headless -u NONE -i NONE -n -c 'mkspell! spell/tecnicismos.add' -c 'qa!' ||
            echo "No se pudo compilar el vocabulario técnico." >&2
    fi
}

if [[ ${1:-} == --diccionario ]]; then
    instalar_diccionario
    exit 0
fi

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
        # python3 puede apuntar a una versión distinta de la predeterminada de APT.
        paquete_venv=$(python3 -c 'import sys; print("python%d.%d-venv" % sys.version_info[:2])')
        if apt-cache show "$paquete_venv" >/dev/null 2>&1; then
            sudo apt-get install -y "$paquete_venv"
        elif ! python3 -c 'import venv, ensurepip' 2>/dev/null; then
            echo "Falta $paquete_venv y no está disponible en los repositorios APT configurados." >&2
            exit 1
        fi
    elif command -v dnf >/dev/null; then
        sudo dnf install -y python3 git neovim ImageMagick curl
    elif command -v pacman >/dev/null; then
        sudo pacman -S --needed python git neovim imagemagick curl
    else echo "Instala Python 3.10+, venv, Git, Neovim, ImageMagick y curl."; exit 1; fi
fi
python3 -m venv .venv
rm -f .venv/lib/python*/site-packages/local-testing.pth
.venv/bin/python -m pip install -r requirements.txt
instalar_diccionario || echo "Puedes reintentar con ./install.sh --diccionario" >&2
./posse.py doctor
