import asyncio
import json
import time
from hashlib import sha256
from nostr_sdk import Event, Keys
from . import banner, blossom, github, html, nostr_1, nostr_30023, relays, state
from .paths import BASE, WEB, save
from .keys import identity
from .article import parse
from .logger import log


def start(p, update=False, dry=False):
    text = p.read_text()
    a = parse(text)
    s = a["slug"]
    print("Markdown validado")
    if dry:
        root = BASE / "state/preview"
        png = banner.generate(a)
        html.build(root, text, a, png)
        keys = Keys.generate()
        now = int(time.time())
        info = dict(created_at=now, published_at=now,
                    image=f"https://blossom.invalid/{sha256(png).hexdigest()}.png")
        events = [nostr_30023.sign(keys, a, info)]
        if not update:
            events.append(nostr_1.sign(keys, a, info))
        if not all(event.verify() for event in events):
            raise RuntimeError("Falló la firma de prueba.")
        preview = root / "nostr" / (s + ".json")
        save(preview, json.dumps([json.loads(e.as_json()) for e in events],
                                 indent=2, ensure_ascii=False))
        print("Firmas verificadas con identidad temporal. URL de prueba y naddr simulada.")
        print("Eventos locales:", preview)
        if not update:
            print("Anuncio Kind 1:", events[1].content(), sep="\n")
        print("Simulación local:", root / f"docs/articles/{s}/index.html")
        return
    keys = identity()
    github.prepare()
    if state.path(s).exists():
        raise ValueError("Hay una operación pendiente. Usa resume " + s)
    old = state.read(WEB / f"metadata/{s}.json")
    if update != bool(old) or update != (WEB / f"articles/{s}.md").exists():
        raise ValueError("Slug ocupado o artículo inexistente. Revisa publish/update.")
    if update and p.stem != s:
        raise ValueError("Conserva el slug del artículo original.")
    pub = keys.public_key().to_hex()
    if old and old["author"] != pub:
        raise ValueError("El autor del artículo es distinto.")
    now = int(time.time())
    info = dict(old, author=pub, published_at=old.get("published_at", now),
                created_at=max(now, old.get("created_at", 0) + 1))
    job = dict(slug=s, text=text, draft=p.name, info=info, update=update)
    state.write(job)
    run(job, keys)


def run(job, keys):
    s, info = job["slug"], job["info"]
    if info["author"] != keys.public_key().to_hex():
        raise ValueError("Identidad distinta de la publicación pendiente.")
    a = parse(job["text"])
    def mark(step):
        job[step] = True
        state.write(job)
        log(step, s)
        print("[OK]", step)
    if not job.get("push"):
        png = banner.generate(a)
        image = BASE / f"state/{s}.png"
        save(image, png)
        print("Portada PNG generada")
        digest = sha256(png).hexdigest()
        if info.get("sha256") != digest:
            info["image"] = blossom.upload(keys, image, blossom.elegir_servidor())
            info["sha256"] = digest
            mark("Blossom")
        job["rev"] = html.build(WEB, job["text"], a, png)
        save(WEB / f"metadata/{s}.json", json.dumps(info, indent=2))
        print("HTML generado y RSS actualizado")
        github.push(a)
        mark("push")
    if not job.get("pages"):
        github.verify(s, job["rev"])
        mark("pages")
    for kind, module in [("30023", nostr_30023), ("1", nostr_1)]:
        if job.get(kind) or (kind == "1" and job["update"]):
            continue
        if kind + "_event" not in job:
            job[kind + "_event"] = module.sign(keys, a, info).as_json()
            state.write(job)
        event = Event.from_json(job[kind + "_event"])
        if not event.verify() or event.author().to_hex() != info["author"]:
            raise ValueError("Firma de evento no válida.")
        def record(done):
            job[kind + "_ok"] = done
            state.write(job)
            log(kind, s, event_id=event.id().to_hex(), relays=done)
        print("Nostr kind", kind)
        asyncio.run(relays.send(event, job.get(kind + "_ok", []), record))
        mark(kind)
    draft = BASE / "drafts" / job["draft"]
    if draft.is_file() and draft.read_text() == job["text"]:
        draft.unlink()
    state.path(s).unlink()
    print("Publicación completada")
