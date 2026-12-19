import asyncio
from datetime import timedelta
from nostr_sdk import ClientBuilder, Proxy, RelayUrl, AckPolicy
from .paths import PROXY, lines


def urls():
    items = {str(RelayUrl.parse(s)) for s in lines("relays/relays.txt") if s.startswith("wss://")}
    if len(items) < 2:
        raise ValueError("Se necesitan dos relays wss distintos.")
    return items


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
