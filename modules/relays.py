import asyncio
from datetime import timedelta
from nostr_sdk import ClientBuilder, Proxy, RelayUrl, AckPolicy
from .paths import PROXY, lines


def urls():
    items = {str(RelayUrl.parse(s)) for s in lines("relays/relays.txt") if s.startswith("wss://")}
    if len(items) < 2:
        raise ValueError("Se necesitan dos relays wss distintos.")
    return items


def verify_tor():
    """Comprueba la salida del proxy sin mostrar la dirección IP."""
    import requests
    print("Comprobando Tor en", PROXY, flush=True)
    with requests.Session() as session:
        session.trust_env = False
        session.proxies = {"https": "socks5h://" + PROXY}
        try:
            response = session.get("https://check.torproject.org/api/ip",
                                   timeout=25, allow_redirects=False)
            response.raise_for_status()
            verified = response.json().get("IsTor") is True
        except (requests.RequestException, ValueError, AttributeError) as exc:
            raise RuntimeError("No se pudo verificar Tor (" + type(exc).__name__ +
                               "). Revisa Tor y el proxy en config.local.toml.") from None
    if not verified:
        raise RuntimeError("Salida Tor sin confirmar. Se cancela la conexión a relays.")
    print("[OK] El servicio de Tor reconoce la salida.", flush=True)


async def check():
    verify_tor()
    print("Conectando a los relays…", flush=True)
    targets = urls()
    client = ClientBuilder().proxy(Proxy.all(PROXY)).build()
    try:
        for url in targets:
            await client.add_relay(RelayUrl.parse(url))
        result = await client.try_connect(timedelta(seconds=25))
        connected = {str(r) for r in result.success}
        for url in sorted(targets):
            print("[OK]" if url in connected else "[SIN CONEXIÓN]", url)
        print(f"Relays conectados: {len(connected)}/{len(targets)}")
        if len(connected) < 2:
            raise RuntimeError("Menos de dos relays disponibles.")
    finally:
        await client.shutdown()


async def attempt(event, pending):
    client = ClientBuilder().proxy(Proxy.all(PROXY)).build()
    try:
        for url in pending:
            await client.add_relay(RelayUrl.parse(url))
        await client.try_connect(timedelta(seconds=20))
        out = await client.send_event(event, ack_policy=AckPolicy.all(),
                                      ok_timeout=timedelta(seconds=20))
        return {str(r) for r in out.success}
    finally:
        await client.shutdown()


async def send(event, confirmed, record):
    targets = urls()
    done = set(confirmed)
    for i in range(1, 4):
        if len(done) >= 2:
            break
        print(f"Intento {i}/3 por Tor")
        try:
            done.update(await asyncio.wait_for(attempt(event, targets - done), 55))
        except Exception as exc:
            print("Fallo de envío:", type(exc).__name__)
        record(sorted(done))
        print("Confirmaciones:", len(done), *sorted(done))
    if len(done) < 2:
        raise RuntimeError("Faltan confirmaciones. Usa resume para reintentar.")
