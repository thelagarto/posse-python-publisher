#!/usr/bin/env python3
"""Gestor de publicación personal."""
import os
import sys
from pathlib import Path
root = Path(__file__).resolve().parent
venv = root / ".venv"
if __name__ == "__main__" and Path(sys.prefix) != venv and (venv / "bin/python").exists():
    os.execv(venv / "bin/python", [str(venv / "bin/python"), str(Path(__file__).resolve()), *sys.argv[1:]])

import argparse
import shutil
import subprocess
from modules import article, editor, github, publisher, state, relays, blossom, stats
from modules.paths import BASE, WEB, KEY, GH, PROXY, save
from modules.keys import identity


def doctor():
    checks = {"Git": shutil.which("git"), "Neovim": shutil.which("nvim"),
              "ImageMagick": shutil.which("magick") or shutil.which("convert"),
              "Diccionario español": (BASE / "spell/es.utf-8.spl").is_file(),
              "Identidad (archivo privado no vacío)": KEY.is_file() and KEY.stat().st_size
              and not KEY.stat().st_mode & 0o077,
              "Configuración GitHub": all(GH.values()), "Relays": relays.urls(),
              "Blossom": blossom.elegir_servidor()}
    for k, v in checks.items():
        print("[OK]" if v else "[PENDIENTE]", k)
    if not checks["Configuración GitHub"]:
        print("Completa usuario, correo y nombre en [github] de config.local.toml.")
        print("Después ejecuta ./configurar-git.sh y ./posse.py doctor.")
    print("Proxy SOCKS configurado (sin comprobar conexión):", PROXY)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description="POSSE · Publicador personal", add_help=False)
    parser.add_argument("-h", "--help", action="help", help="Mostrar esta ayuda")
    parser.add_argument("accion", choices="new drafts edit publish update resume doctor check-key check-tor check-blossom test-blossom stats".split(),
                        help="Crear, listar, editar, publicar, actualizar, reanudar, diagnosticar o validar identidad")
    parser.add_argument("nombre", nargs="?", help="Nombre del borrador o slug de la publicación")
    parser.add_argument("--dry-run", action="store_true", help="Simulación local sin publicar")
    args = parser.parse_args()
    action = args.accion
    drafts = BASE / "drafts"
    drafts.mkdir(exist_ok=True)
    if action == "stats":
        if not WEB.is_dir():
            raise ValueError("Primero clona publicaciones con ./configurar-git.sh")
        print(stats.render(stats.calculate(WEB)))
        return
    if action == "doctor":
        return doctor()
    if action == "test-blossom":
        return blossom.test_upload(args.dry_run)
    if action == "check-blossom":
        return blossom.check()
    if action == "check-tor":
        import asyncio
        return asyncio.run(relays.check())
    if action == "check-key":
        identity()
        print("Identidad válida")
        return
    if action == "drafts":
        for p in sorted(drafts.glob("*.md")):
            print(p.stem)
        return
    if action == "new":
        p = editor.new()
    else:
        name = article.slug((args.nombre or "").removesuffix(".md"))
        if action == "resume":
            job = state.read(state.path(name))
            if not job or args.dry_run:
                raise ValueError("Se necesita una publicación pendiente y resume sin --dry-run.")
            keys = identity()
            github.prepare(resume=True)
            return publisher.run(job, keys)
        p = drafts / (name + ".md")
        original = WEB / "articles" / p.name
        if action == "edit" and not p.exists():
            if not original.exists() and not args.dry_run:
                github.prepare()
            if original.exists():
                save(p, original.read_bytes())
        if not p.is_file():
            raise ValueError("No existe el borrador. Usa drafts o edit SLUG.")
    update = action == "update" or (action == "edit" and (WEB / "articles" / p.name).exists())
    edit = action in ("new", "edit")
    while True:
        (editor.edit if edit else editor.show)(p)
        try:
            a = article.parse(p.read_text())
            if not update and (WEB / "articles" / (a["slug"] + ".md")).exists():
                raise ValueError("Slug ocupado. Usa edit para corregir el artículo.")
            valid = True
        except ValueError as exc:
            print(exc)
            valid = False
        option = ("[P] Actualizar " if update else "[P] Publicar ") if valid else ""
        choice = input(option + "[E] Editar [G] Guardar borrador [S] Salir conservando borrador: ").lower()
        if choice == "p" and valid:
            return publisher.start(p, update, args.dry_run)
        if choice in ("g", "s", ""):
            print("Borrador guardado:", p.stem)
            return
        edit = choice == "e"


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        sys.exit("Interrumpido. Se conservan los borradores.")
    except (ValueError, RuntimeError) as exc:
        sys.exit("Error: " + str(exc))
    except Exception as exc:
        sys.exit("Error: " + type(exc).__name__ + ". Revisa la configuración y las operaciones pendientes.")
