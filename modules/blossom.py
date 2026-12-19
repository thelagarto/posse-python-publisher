import base64
import hashlib
import mimetypes
import random
import re

import time

from urllib.parse import urljoin, urlsplit

import requests
from nostr_sdk import EventBuilder, Kind, Tag
from .paths import BASE, PROXY
SERVERS = BASE / "blossom/servers.txt"
TOR = "socks5h://" + PROXY


def listar_servidores():
    servidores = []
    for linea in SERVERS.read_text(encoding="utf-8").splitlines():
        servidor = linea.split("#", 1)[0].strip().lower()
        if not servidor:
            continue
        if not re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+", servidor):
            raise ValueError(f"Dominio incorrecto en {SERVERS.name}: {servidor}")
        if servidor not in servidores:
            servidores.append(servidor)
    if not servidores:
        raise ValueError("La lista de servidores Blossom está vacía")
    return servidores


def elegir_servidor():
    return random.choice(listar_servidores())


def check():
    """Comprueba HTTPS sin enviar datos de autor ni subir imágenes."""
    from .relays import verify_tor
    verify_tor()
    servidores = listar_servidores()
    respuestas = 0
    with requests.Session() as session:
        session.trust_env = False
        session.proxies = {"http": TOR, "https": TOR}
        for host in servidores:
            try:
                r = session.head(f"https://{host}/upload", timeout=20, allow_redirects=False)
                respuestas += 1
                print(f"[HTTP {r.status_code}] {host}", flush=True)
            except requests.RequestException as exc:
                print(f"[{type(exc).__name__}] {host}", flush=True)
    print(f"Respuestas HTTPS: {respuestas}/{len(servidores)}. Sin probar subidas.")
    if not respuestas:
        raise RuntimeError("Ningún servidor respondió por HTTPS.")


def comprobar_https(url):
    if not isinstance(url, str) or any(c.isspace() for c in url):
        raise RuntimeError("URL HTTPS no válida")
    destino = urlsplit(url)
    if (destino.scheme != "https" or not destino.hostname or
            destino.username is not None or destino.password is not None):
        raise RuntimeError("URL HTTPS no válida")


def upload(keys, imagen, servidor):
    if not 0 < imagen.stat().st_size <= 20 * 1024 * 1024:
        raise ValueError("Tamaño fuera del límite de 20 MiB")
    datos = imagen.read_bytes()
    if not 0 < len(datos) <= 20 * 1024 * 1024:
        raise ValueError("Tamaño fuera del límite de 20 MiB")
    sha = hashlib.sha256(datos).hexdigest()
    tags = [
        Tag.parse(["t", "upload"]),
        Tag.parse(["expiration", str(int(time.time()) + 300)]),
        Tag.parse(["x", sha]),
        Tag.parse(["server", servidor]),
    ]
    evento = EventBuilder(Kind(24242), "Upload image").tags(tags).finalize_unsigned(keys.public_key())
    evento = keys.sign_event(evento)
    # Primal exige Base64 estándar; los otros tres aceptaron URL-safe.
    if servidor == "blossom.primal.net":
        token = base64.b64encode(evento.as_json().encode()).decode()
    else:
        token = base64.urlsafe_b64encode(evento.as_json().encode()).decode().rstrip("=")

    # Tanto la subida como la comprobación utilizan Tor, sin alternativa directa.
    with requests.Session() as session:
        session.trust_env = False
        session.proxies = {"http": TOR, "https": TOR}
        print(f"Subiendo: {imagen.name} ({len(datos)} bytes)", flush=True)
        respuesta = session.put(f"https://{servidor}/upload", data=datos, headers={
            "Authorization": "Nostr " + token,
            "Content-Type": mimetypes.guess_type(imagen.name)[0],
            "X-SHA-256": sha,
        }, timeout=120, allow_redirects=False)
        print(f"HTTP: {respuesta.status_code}", flush=True)
        if respuesta.status_code not in (200, 201):
            raise RuntimeError(f"HTTP {respuesta.status_code}")

        resultado = respuesta.json()
        if not isinstance(resultado, dict) or resultado.get("sha256") != sha or not resultado.get("url"):
            raise RuntimeError("Blossom devolvió una URL o SHA256 incorrectos")
        url = resultado["url"]
        comprobar_https(url)

        # Verificar los bytes, siguiendo hasta cinco redirecciones HTTPS.
        # Nunca reenviar la autorización Nostr durante la descarga.
        print("Verificando imagen mediante Tor...", flush=True)
        digest = hashlib.sha256()
        total = 0
        descarga = url
        for salto in range(6):
            comprobar_https(descarga)
            with session.get(descarga, timeout=120, stream=True,
                             allow_redirects=False) as respuesta:
                if respuesta.status_code in (301, 302, 303, 307, 308):
                    if salto == 5 or not respuesta.headers.get("Location"):
                        raise RuntimeError("Redirección de descarga no válida o excesiva")
                    descarga = urljoin(descarga, respuesta.headers["Location"])
                    continue
                if respuesta.status_code != 200:
                    raise RuntimeError(f"Error de verificación HTTP {respuesta.status_code}")
                for bloque in respuesta.iter_content(65536):
                    total += len(bloque)
                    if total > len(datos):
                        raise RuntimeError("La imagen remota supera el tamaño original")
                    digest.update(bloque)
                break
        if total != len(datos) or digest.hexdigest() != sha:
            raise RuntimeError("La imagen remota no coincide con la original")
    return url


def test_upload(dry_run=False):
    """Genera una portada neutra sin leer borradores ni publicar en relays."""
    from . import banner, keys, relays
    from .paths import save

    image = BASE / "state/prueba-blossom.png"
    data = banner.generate({"category": "nostr", "banner": "POSSE · Prueba de portada"})
    save(image, data)
    print("Portada local:", image)
    print("SHA256:", hashlib.sha256(data).hexdigest())
    if dry_run:
        return
    server = elegir_servidor()
    print("Servidor:", server)
    print("La imagen podrá ser pública y el servidor recibirá tu identidad Nostr.")
    if input("Escribe SUBIR para autorizar una subida por Tor: ").strip() != "SUBIR":
        print("Cancelado. Solo se generó la imagen local.")
        return
    relays.verify_tor()
    if image.read_bytes() != data:
        raise RuntimeError("La portada cambió. Vuelve a ejecutar la prueba.")
    url = upload(keys.identity(), image, server)
    print("[OK] Descarga verificada por tamaño y SHA256.")
    print("URL:", url)
