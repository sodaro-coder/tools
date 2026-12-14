import io
import json
import os
import tempfile
import unittest
import urllib.error
import urllib.request
import zipfile

_TMP = tempfile.mkdtemp()
os.environ.setdefault("XDG_DATA_HOME", _TMP)
os.environ.pop("LOCALAPPDATA", None)

from synthetic_save import asav, test_keys  # noqa: E402
from test_platforms import victory_zip  # noqa: E402

from xboxlab import server, server_extras  # noqa: E402
from xboxlab.save import container, emulator  # noqa: E402


class ServerExtrasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.serve(0)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        cls.saved_load = server.STATE.keys.load
        server.STATE.keys.load = lambda: test_keys()

    @classmethod
    def tearDownClass(cls):
        server.STATE.keys.load = cls.saved_load
        cls.httpd.shutdown()

    def call(self, method, path, body=None, raw=False):
        headers = {"X-STUMF-Token": server.STATE.token}
        data = body if isinstance(body, bytes) or body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.base + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(request) as response:
                payload = response.read()
                return response.status, payload if raw else json.loads(payload)
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read() or b"{}")

    def tearDown(self):
        self.call("POST", "/api/save/close")

    def test_presets_apply_and_undo(self):
        self.call("POST", "/api/save/open?name=SARC0003", asav())
        status, listed = self.call("GET", "/api/presets")
        self.assertEqual(status, 200)
        self.assertEqual(listed["presets"][0]["id"], "story-start-kit")
        status, r = self.call("POST", "/api/presets/apply", {"id": "story-start-kit"})
        self.assertEqual(status, 200, r)
        self.assertEqual(len(r["summary"]["changes"]), 1)
        self.assertEqual(r["summary"]["balances"]["Lucia"]["cash"], 20000)
        status, cap = self.call("POST", "/api/presets/capture", {"name": "Server test loadout"})
        self.assertEqual(status, 200, cap)
        pid = cap["saved"]["id"]
        status, r = self.call("POST", "/api/presets/delete", {"id": pid})
        self.assertFalse(any(p["id"] == pid for p in r["presets"]))
        status, bad = self.call("POST", "/api/presets/save", {"preset": {"name": "x", "characters": {}}})
        self.assertEqual((status, bad["error"]), (400, "bad_preset"))
        status, summary = self.call("POST", "/api/save/undo")
        self.assertEqual(summary["balances"]["Lucia"]["cash"], 1500)

    def test_diff_routes(self):
        self.call("POST", "/api/save/open?name=SARC0003", asav())
        self.call("POST", "/api/save/cash", {"character": 1, "amount": 777})
        status, d = self.call("POST", "/api/save/diff", {"against": "original"})
        self.assertEqual(status, 200, d)
        self.assertEqual(d["counts"]["changed"], 3)
        self.assertTrue(any(r.get("what") == "Jason: Cash" for r in d["rows"]))
        status, d = self.call("POST", "/api/save/diff?name=other.sav&q=cash", asav())
        self.assertEqual(status, 200, d)
        self.assertTrue(all("cash" in json.dumps(r).lower() for r in d["rows"]))
        status, d = self.call("POST", "/api/save/diff?name=other.sav&swap=1", asav())
        cash = next(r for r in d["rows"] if r.get("what") == "Jason: Cash")
        self.assertEqual((cash["old"], cash["new"]), (777, 300))
        status, vault = self.call("GET", "/api/vault")
        backup = vault["backups"][0]["path"]
        status, d = self.call("POST", "/api/save/diff", {"against": "vault", "path": backup})
        self.assertEqual(status, 200, d)

    def test_ports_scan_open_export(self):
        status, scan = self.call("POST", "/api/ports/scan?name=export.zip", victory_zip())
        self.assertEqual(status, 200, scan)
        self.assertTrue(scan["victoryExport"])
        index = next(s["index"] for s in scan["saves"] if s["slot"] == "SARC0003")
        status, summary = self.call("POST", "/api/ports/open", {"index": index})
        self.assertEqual((status, summary["source"]), (200, "port"))
        status, cur = self.call("GET", "/api/ports/current")
        self.assertTrue(cur["open"] and cur["victoryExport"])
        self.call("POST", "/api/save/cash", {"character": 0, "amount": 2468})
        status, payload = self.call("GET", "/api/ports/export?form=import", raw=True)
        self.assertEqual(status, 200)
        again = emulator.scan_bytes(payload, "x.zip")
        edited = next(s for s in again.saves if s.slot == "SARC0003")
        jsav, _ = container.decode(edited.data, test_keys())
        self.assertIn(b"2468", jsav)
        status, payload = self.call("GET", "/api/ports/export?form=slot", raw=True)
        self.assertTrue(any(n.endswith("/v3/0") for n in zipfile.ZipFile(io.BytesIO(payload)).namelist()))
        self.call("POST", "/api/save/close")
        status, err = self.call("GET", "/api/ports/export?form=slot")
        self.assertEqual(status, 400)
        status, err = self.call("POST", "/api/ports/scan?name=x.bin", b"hello")
        self.assertEqual(status, 400)

    def test_update_check_is_opt_in(self):
        calls = []
        real = server_extras.update_check
        server_extras.update_check = lambda: calls.append(1) or {"newer": False}
        try:
            self.call("POST", "/api/update/settings", {"enabled": False})
            status, r = self.call("POST", "/api/update/check", {"manual": False})
            self.assertEqual((status, r), (200, {"skipped": True}))
            self.assertEqual(calls, [])
            status, r = self.call("POST", "/api/update/check", {"manual": True})
            self.assertEqual(calls, [1])
            self.call("POST", "/api/update/settings", {"enabled": True})
            status, r = self.call("GET", "/api/update/settings")
            self.assertTrue(r["enabled"])
            self.call("POST", "/api/update/check", {"manual": False})
            self.assertEqual(calls, [1, 1])
        finally:
            server_extras.update_check = real
            self.call("POST", "/api/update/settings", {"enabled": False})


if __name__ == "__main__":
    unittest.main()
