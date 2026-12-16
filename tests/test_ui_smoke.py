"""Drives the real web UI in a headless browser: start page, open a save, every edit area, review, save & send and
every tool page, failing on any script error or failed API call. Needs Playwright with a browser installed
(`pip install playwright && playwright install chromium`); without one the test is skipped.

Set STUMF_UI_SHOTS to a folder to also keep screenshots of each screen at 1440x900 and 420 wide."""
import os
import tempfile
import unittest
from pathlib import Path

_TMP = tempfile.mkdtemp()
os.environ.setdefault("XDG_DATA_HOME", _TMP)
os.environ.pop("LOCALAPPDATA", None)

from synthetic_save import asav, test_keys  # noqa: E402

from xboxlab import server  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover - depends on the machine
    sync_playwright = None

PAGES = ["#/review", "#/review/compare", "#/send", "#/xbox", "#/restore", "#/vault", "#/ports", "#/files",
         "#/research", "#/settings"]


class UiSmokeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if sync_playwright is None:
            raise unittest.SkipTest("Playwright isn't installed")
        cls.pw = sync_playwright().start()
        try:
            cls.browser = cls.pw.chromium.launch()
        except Exception as exc:  # no browser downloaded, or it can't run here
            cls.pw.stop()
            raise unittest.SkipTest(f"no headless browser: {str(exc).splitlines()[0]}")
        cls.saved_load = server.STATE.keys.load
        server.STATE.keys.load = lambda: test_keys()
        cls.httpd = server.serve(0)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        shots = os.environ.get("STUMF_UI_SHOTS")
        cls.shots = Path(shots) if shots else None
        if cls.shots:
            cls.shots.mkdir(parents=True, exist_ok=True)

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        server.STATE.keys.load = cls.saved_load
        cls.browser.close()
        cls.pw.stop()

    def drive(self, width, height):
        page = self.browser.new_page(viewport={"width": width, "height": height})
        problems = []
        page.on("pageerror", lambda exc: problems.append(f"script error: {exc}"))
        page.on("console", lambda msg: msg.type == "error" and problems.append(f"console: {msg.text}"))
        page.on("response", lambda r: "/api/" in r.url and r.status >= 400
                and problems.append(f"{r.request.method} {r.url} -> {r.status}"))

        def shot(name):
            page.wait_for_timeout(150)
            if self.shots:
                page.screenshot(path=str(self.shots / f"{name}-{width}.png"), full_page=width > 500)

        page.goto(self.base + "/#/start")
        page.wait_for_selector("#view h1")
        self.assertIn("STUMF", page.title())
        shot("start")
        with page.expect_file_chooser() as chooser:
            page.click("#s-open")
        chooser.value.set_files({"name": "Save Game Data", "mimeType": "application/octet-stream", "buffer": asav()})
        page.wait_for_function("location.hash === '#/edit'")
        page.wait_for_selector("a.choice[href^='#/edit/']")
        shot("edit")
        areas = page.eval_on_selector_all("a[href^='#/edit/']", "els => [...new Set(els.map(e => e.getAttribute('href')))]")
        self.assertGreater(len(areas), 5)
        for href in areas:
            page.goto(self.base + "/" + href)
            page.wait_for_selector("#view h1")
            page.wait_for_function("!document.querySelector('#view .loading')", timeout=10000)
            self.assertIsNone(page.query_selector("#view .state.bad"), href)
            shot("area-" + href.rsplit("/", 1)[-1])
        for href in PAGES:
            page.goto(self.base + "/" + href)
            page.wait_for_selector("#view h1")
            shot(href.strip("#/").replace("/", "-"))
        page.keyboard.press("Control+k")
        page.wait_for_selector(".palette input")
        page.keyboard.press("Escape")
        page.close()
        self.assertEqual(problems, [])

    def test_every_screen_at_desktop_and_phone_width(self):
        try:
            self.drive(1440, 900)
            self.drive(420, 900)
        finally:
            server.STATE.session = None


if __name__ == "__main__":
    unittest.main()
