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

    def test_check_tor(self):
        with patch("requests.Session") as session, patch.object(relays, "ClientBuilder") as builder:
            http = session.return_value.__enter__.return_value
            http.get.return_value.json.return_value = {"IsTor": False}
            with self.assertRaises(RuntimeError):
                asyncio.run(relays.check())
            builder.assert_not_called()
            self.assertEqual(http.proxies["https"], "socks5h://" + relays.PROXY)
            http.get.return_value.json.return_value = {"IsTor": True}
            client = AsyncMock()
            builder.return_value.proxy.return_value.build.return_value = client
            client.try_connect.return_value.success = sorted(relays.urls())[:2]
            asyncio.run(relays.check())
            client.send_event.assert_not_called()
            client.shutdown.assert_awaited_once()

    def test_check_blossom(self):
        from modules import blossom
        with patch.object(relays, "verify_tor") as verify, patch("requests.Session") as session:
            http = session.return_value.__enter__.return_value
            http.head.return_value.status_code = 405
            blossom.check()
            verify.assert_called_once()
            self.assertEqual(http.proxies["https"], "socks5h://" + relays.PROXY)
            self.assertEqual(http.head.call_count, len(blossom.listar_servidores()))
            http.put.assert_not_called()
            verify.side_effect = RuntimeError("Sin Tor")
            session.reset_mock()
            with self.assertRaises(RuntimeError):
                blossom.check()
            session.assert_not_called()

    def test_signed_upload(self):
        import hashlib
        from modules import blossom
        with tempfile.TemporaryDirectory() as d, patch("requests.Session") as session:
            image = Path(d) / "test.png"
            image.write_bytes(b"test")
            http = session.return_value.__enter__.return_value
            http.put.return_value.status_code = 201
            url = "https://example.org/test.png"
            http.put.return_value.json.return_value = dict(url=url, sha256=hashlib.sha256(b"test").hexdigest())
            response = http.get.return_value.__enter__.return_value
            response.status_code = 200
            response.iter_content.return_value = [b"test"]
            keys = Keys.generate()
            self.assertEqual(blossom.upload(keys, image, "example.org"), url)
            self.assertNotIn("headers", http.get.call_args.kwargs)
            response.iter_content.return_value = [b"otro"]
            with self.assertRaisesRegex(RuntimeError, "no coincide"):
                blossom.upload(keys, image, "example.org")

    def test_preview_events(self):
        with tempfile.TemporaryDirectory() as d, patch.object(pub, "BASE", Path(d)), \
             patch.object(pub, "identity") as identity, patch.object(pub.github, "prepare") as prepare, \
             patch.object(pub.blossom, "upload") as upload, patch.object(relays, "send") as send:
            p = Path(d) / "prueba.md"
            p.write_text(TEXT)
            for update, expected in [(False, [30023, 1]), (True, [30023])]:
                pub.start(p, update=update, dry=True)
                events = json.loads((Path(d) / "state/preview/nostr/prueba.json").read_text())
                self.assertEqual([e["kind"] for e in events], expected)
                self.assertEqual(events[0]["content"], "Hola")
            for action in (identity, prepare, upload, send):
                action.assert_not_called()

    def test_stats(self):
        from datetime import date
        from modules import stats
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            folder = root / "articles"
            folder.mkdir()
            today = date(2027, 1, 2)
            self.assertEqual(stats.calculate(root, today)["current"], 0)
            for i, day in enumerate(["2026-12-31","2027-01-01","2027-01-01","2027-01-04"]):
                (folder / f"{i}.md").write_text(TEXT.replace("2026-12-19", day))
            result = stats.calculate(root, today)
            self.assertEqual((result["count"], result["annual"], result["current"]), (3, 2, 2))
            self.assertEqual(stats.calculate(root, date(2027, 1, 3))["current"], 0)
            path = folder / "1.md"
            path.write_text(path.read_text() + "Mundo")
            result = stats.calculate(root, today)
            self.assertEqual((result["words"], result["best"], result["count"]), (4, 2, 3))
            readme = root / "README.md"
            readme.write_text("# Mi archivo")
            stats.update_readme(root)
            stats.update_readme(root)
            self.assertEqual(readme.read_text().count(stats.START), 1)
            self.assertTrue(readme.read_text().startswith("# Mi archivo"))
