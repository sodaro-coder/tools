"""Static checks on the web UI as the server hands it out: every asset is served with the right type, nothing is
loaded from the network, the security model (token header, CSP-safe scripts) is intact, and every API route has a
screen that calls it."""
import os
import re
import tempfile
import unittest
import urllib.request
from pathlib import Path

_TMP = tempfile.mkdtemp()
os.environ.setdefault("XDG_DATA_HOME", _TMP)
os.environ.pop("LOCALAPPDATA", None)

from xboxlab import server  # noqa: E402

WEB = Path(server.__file__).resolve().parent / "web"
INDEX = (WEB / "index.html").read_text(encoding="utf-8")
SCRIPTS = re.findall(r'<script\b[^>]*\bsrc="([^"]+)"', INDEX)
LINKS = re.findall(r'<link\b[^>]*\bhref="([^"]+)"', INDEX)
JS = {p.name: p.read_text(encoding="utf-8") for p in sorted(WEB.glob("*.js"))}
CSS = (WEB / "app.css").read_text(encoding="utf-8")

# Routes the UI reaches some other way, or that exist only for scripts and tests.
NOT_FROM_THE_UI: set[tuple[str, str]] = set()


class WebAssetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.serve(0)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def fetch(self, rel):
        with urllib.request.urlopen(f"{self.base}/{rel}") as response:
            return response.status, response.headers, response.read()

    def test_every_referenced_asset_is_served_as_itself(self):
        expected = {".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".woff2": "font/woff2"}
        assets = SCRIPTS + LINKS + re.findall(r'url\((?!["\']?data:)["\']?([^)"\']+)', CSS)
        self.assertGreater(len(assets), 20)
        for rel in assets:
            with self.subTest(rel=rel):
                status, headers, body = self.fetch(rel)
                self.assertEqual(status, 200)
                # A missing file falls back to index.html, so compare the bytes, not just the status.
                self.assertEqual(body, (WEB / rel).read_bytes())
                self.assertTrue(headers["Content-Type"].startswith(expected[Path(rel).suffix]), headers["Content-Type"])

    def test_every_script_file_is_loaded_in_order(self):
        self.assertEqual(sorted(SCRIPTS), sorted(JS), "every web/*.js is loaded once, and nothing else")
        self.assertEqual(SCRIPTS[0], "ui.js", "the shared helpers load first")
        self.assertEqual(SCRIPTS[-1], "app.js", "the app shell loads last, after every feature registered itself")
        for name, src in JS.items():
            with self.subTest(file=name):
                self.assertIn('"use strict"', src[:600])

    def test_nothing_is_loaded_from_the_network(self):
        remote = re.compile(r"""(?:src|href)\s*=\s*["']?(?:https?:)?//|url\(\s*["']?(?:https?:)?//|@import""", re.I)
        self.assertIsNone(remote.search(INDEX))
        self.assertIsNone(remote.search(CSS))
        for name, src in JS.items():
            with self.subTest(file=name):
                self.assertNotRegex(src, r"\bimport\s*\(|new\s+WebSocket|EventSource|importScripts")
                self.assertNotRegex(src, r"""fetch\(\s*["'`]https?:""")
                # Literal web addresses only ever appear as links a person clicks, never as something loaded.
                for m in re.finditer(r"https?://[^\s\"'`<>)]+", src):
                    line = src[src.rfind("\n", 0, m.start()) + 1: src.find("\n", m.end())]
                    self.assertRegex(line, r"<a\b[^>]*href=", f"{m.group(0)} in {name}")

    def test_token_header_and_csp_safe_markup(self):
        self.assertIn('<meta name="stumf-token" content="__STUMF_TOKEN__">', INDEX)
        self.assertIn('querySelector(\'meta[name="stumf-token"]\')', JS["ui.js"])
        self.assertIn('"X-STUMF-Token": TOKEN', JS["ui.js"])
        # Only ui.js talks to the server directly; everything else goes through its api() helper.
        for name, src in JS.items():
            if name != "ui.js":
                with self.subTest(file=name):
                    self.assertNotRegex(src, r"\bfetch\(|XMLHttpRequest")
        # script-src 'self' blocks inline scripts and inline event handlers, so there must be none.
        self.assertEqual(re.findall(r"<script\b(?![^>]*\bsrc=)", INDEX), [])
        self.assertIsNone(re.search(r"<script\b[^>]*>(?!</script>)", INDEX))
        for name, src in [("index.html", INDEX), *JS.items()]:
            with self.subTest(file=name):
                self.assertIsNone(re.search(r"""<[a-z][^>]*\son[a-z]+\s*=\s*["']""", src), "inline event handler")
                self.assertNotRegex(src, r"javascript:|\beval\(|new Function\(")
        with urllib.request.urlopen(self.base + "/") as response:
            csp = response.headers["Content-Security-Policy"]
            self.assertIn("script-src 'self'", csp)
            self.assertIn("connect-src 'self'", csp)
            self.assertNotIn("__STUMF_TOKEN__", response.read().decode())

    def test_every_api_route_has_a_screen_and_every_call_has_a_route(self):
        routes = {(m, p) for (m, p) in server.ROUTES}
        paths = {p for (_, p) in routes} | {"/api/save/export"}  # the export download is answered by the handler itself
        called = set()
        for src in JS.values():
            called.update(re.findall(r"""["'`](/api/[a-z0-9/_-]+)""", src))
        self.assertEqual(sorted(c for c in called if c not in paths), [], "the UI calls routes that don't exist")
        missing = sorted(f"{m} {p}" for (m, p) in routes if p not in called and (m, p) not in NOT_FROM_THE_UI)
        self.assertEqual(missing, [], "API routes without a screen")

    def test_web_folder_is_packaged(self):
        pyproject = (WEB.parents[1] / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn('"web/*", "web/fonts/*"', pyproject)
        for path in WEB.rglob("*"):
            if path.is_file():
                with self.subTest(path=path.relative_to(WEB)):
                    self.assertIn(path.parent.relative_to(WEB).as_posix(), (".", "fonts"))


if __name__ == "__main__":
    unittest.main()
