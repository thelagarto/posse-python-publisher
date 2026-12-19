import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, AsyncMock
from xml.etree import ElementTree
from nostr_sdk import Keys
from modules import publisher as pub, article, state, logger, relays

TEXT = """---
title: "Prueba"
slug: prueba
date: 2026-12-19
category: hack
tags: [wifi]
banner: "¿Qué es WiFi?"
summary: "Resumen de prueba"
---
Hola
"""


class TestPosse(unittest.TestCase):
    def test_validate(self):
        self.assertEqual(article.words(TEXT), 1)
        for t in ("prueba", "title", "tags", "summary", "category", "banner"):
            with self.assertRaises(ValueError):
                article.parse(TEXT.replace(t, "INVALIDO", 1))

    def test_template_and_contrast(self):
        from modules import editor, banner
        from modules.paths import BASE
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "templates").symlink_to(BASE / "templates")
            with patch.object(editor, "BASE", root):
                text = editor.new().read_text()
            self.assertIn(", ".join(editor.CONFIG["colores"]), text)
            with self.assertRaisesRegex(ValueError, "category"):
                article.parse(text + "Una palabra")
            for category in editor.CONFIG["colores"]:
                a = article.parse(text.replace('category: ""', f'category: "{category}"') + "Hola")
                self.assertEqual(a["category"], category)
        self.assertEqual(banner.ink_for("#FEFAF8"), "black")
        self.assertEqual(banner.ink_for("#15803D"), "white")

    def test_limit(self):
        attempt = AsyncMock(return_value={"r"})
        with patch.object(relays, "attempt", attempt), self.assertRaises(RuntimeError):
            asyncio.run(relays.send(None, [], lambda done: None))
        self.assertEqual(attempt.await_count, 3)

    def test_flow(self):
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            web = base / "publicaciones"
            draft = base / "drafts/prueba.md"
            draft.parent.mkdir()
            draft.write_text(TEXT)
            keys = Keys.generate()
            for mod in (pub, state, logger):
                ctx = patch.object(mod, "BASE", base)
                ctx.start()
                self.addCleanup(ctx.stop)
            seen = []
            async def accept(event, pending):
                self.assertTrue(event.verify())
                seen.append(event)
                return set(sorted(pending)[:1])
            with patch.object(pub, "WEB", web), patch.object(pub, "identity", return_value=keys), \
                 patch.object(pub, "github") as gh, patch.object(relays, "attempt", accept), \
                 patch.object(pub.blossom, "upload", return_value="https://example.org/i.png") as upload:
                gh.verify.side_effect = [RuntimeError("Pendiente"), None, None]
                with self.assertRaises(RuntimeError):
                    pub.start(draft)
                pub.run(state.read(state.path("prueba")), keys)
                self.assertEqual(gh.push.call_count, 1)
                self.assertEqual(len(seen), 4)
                self.assertEqual(seen[0].id(), seen[1].id())
                self.assertIn("nostr:naddr1", seen[-1].content())
                self.assertNotIn("https:", seen[-1].content())
                draft.write_text(TEXT + "Corregido")
                pub.start(draft, update=True)
                self.assertEqual(len(seen), 6)
                self.assertEqual(upload.call_count, 1)
                self.assertEqual(json.loads(seen[-1].as_json())["kind"], 30023)
                ElementTree.parse(web / "docs/rss.xml")
                self.assertIn("Corregido", (web / "docs/articles/prueba/index.html").read_text())
                self.assertEqual((web / "images/prueba.png").read_bytes()[:4], b"\x89PNG")

    def test_git_local(self):
        import subprocess
        from modules import github
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            remote = base / "remote.git"
            repo = base / "publicaciones"
            subprocess.run(["git", "init", "-q", "--bare", "-b", "main", remote], check=True)
            subprocess.run(["git", "init", "-q", "-b", "main", repo], check=True)
            with patch.object(github, "WEB", repo), patch.object(github, "REMOTE", str(remote)), \
                 patch.object(github, "GH", dict(usuario="test",nombre="Prueba",correo="test@example.org")):
                g = github.git
                g("remote", "add", "origin", str(remote))
                github.prepare()
                a = article.parse(TEXT)
                pub.html.build(repo, TEXT, a, b"PNG")
                pub.save(repo / "metadata/prueba.json", "{}")
                github.push(a)
                github.prepare()
                self.assertEqual(g("rev-parse","HEAD"),g("rev-parse","origin/main"))
                self.assertEqual(g("log","-1","--format=%ae"),"test@example.org")

    def test_socks_local(self):
        async def test():
            requests = []
            async def proxy(reader, writer):
                version, count = await reader.readexactly(2)
                await reader.readexactly(count)
                writer.write(b"\x05\x00")
                await writer.drain()
                header = await reader.readexactly(5)
                host = await reader.readexactly(header[4])
                requests.append((version, header[3], host))
                writer.close()
            async with await asyncio.start_server(proxy, "127.0.0.1", 0) as server:
                if not server.sockets:
                    self.skipTest("El entorno no permite abrir un servidor TCP local")
                port = server.sockets[0].getsockname()[1]
                with patch.object(relays, "PROXY", f"127.0.0.1:{port}"):
                    event = pub.nostr_1.sign(Keys.generate(), article.parse(TEXT), {})
                    try:
                        await asyncio.wait_for(relays.attempt(event, {"wss://relay.invalid"}), 3)
                    except Exception:
                        pass
                self.assertIn((5, 3, b"relay.invalid"), requests)
        asyncio.run(test())
