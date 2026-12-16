import io
import json
import os
import tempfile
import unittest
import urllib.error
import urllib.request
import zipfile

_TMP = tempfile.mkdtemp()
os.environ["XDG_DATA_HOME"] = _TMP
os.environ.pop("LOCALAPPDATA", None)

from synthetic_save import asav, test_keys  # noqa: E402

from xboxlab import server  # noqa: E402
from xboxlab.save import container  # noqa: E402


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.serve(0)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        server.STATE.keys.load = lambda: test_keys()  # synthetic keys stand in for the user's

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()

    def call(self, method, path, body=None, token=True, raw=False, host=None):
        headers = {}
        if token:
            headers["X-STUMF-Token"] = server.STATE.token
        if host:
            headers["Host"] = host
        data = body if isinstance(body, bytes) or body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.base + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(request) as response:
                payload = response.read()
                return response.status, payload if raw else json.loads(payload)
        except urllib.error.HTTPError as err:
            text = err.read()
            try:
                return err.code, json.loads(text or b"{}")
            except ValueError:
                return err.code, {"raw": text.decode(errors="replace")}

    def test_token_and_host_are_required(self):
        self.assertEqual(self.call("GET", "/api/status", token=False)[0], 403)
        self.assertEqual(self.call("GET", "/api/status", host="evil.example")[0], 403)
        status, body = self.call("GET", "/api/status")
        self.assertEqual(status, 200)
        self.assertGreater(body["names"], 1000)

    def test_index_carries_token_and_csp(self):
        with urllib.request.urlopen(self.base + "/") as response:
            html = response.read().decode()
            self.assertIn(server.STATE.token, html)
            self.assertIn("script-src 'self'", response.headers["Content-Security-Policy"])

    def test_open_edit_export_flow(self):
        status, summary = self.call("POST", "/api/save/open?name=SARC0003", asav())
        self.assertEqual(status, 200, summary)
        self.assertTrue(os.path.isfile(summary["backup"]))
        status, result = self.call("POST", "/api/save/cash", {"character": 0, "amount": 15000})
        self.assertEqual(status, 200, result)
        self.assertEqual(len(result["summary"]["changes"]), 1)
        status, bad = self.call("POST", "/api/save/cash", {"character": 0, "amount": 999999})
        self.assertEqual((status, bad["error"]), (400, "out_of_range"))
        status, payload = self.call("GET", "/api/save/export?platform=xbox", raw=True)
        self.assertEqual(status, 200)
        names = zipfile.ZipFile(io.BytesIO(payload)).namelist()
        self.assertIn("SARC0003/Save Game Data", names)
        data = zipfile.ZipFile(io.BytesIO(payload)).read("SARC0003/Save Game Data")
        jsav, _ = container.decode(data, test_keys())
        self.assertIn(b"15000", jsav)
        status, vault = self.call("GET", "/api/vault")
        self.assertTrue(any(b["valid"] for b in vault["backups"]))
        self.call("POST", "/api/save/close")

    def test_garage_routes_and_undo(self):
        status, _ = self.call("POST", "/api/save/open?name=SARC0003", asav())
        self.assertEqual(status, 200)
        status, view = self.call("GET", "/api/save/garage")
        self.assertEqual((status, view["count"]), (200, 1))
        guid = view["cars"][0]["guid"]
        status, r = self.call("POST", "/api/save/garage", {"action": "edit", "edits": [{"guid": guid, "untrack": True}]})
        self.assertEqual(status, 200, r)
        self.assertEqual(r["garage"]["cars"][0]["trackers"], [])
        status, r = self.call("POST", "/api/save/garage", {"action": "add", "cars": [{"model": "aleutian"}]})
        self.assertEqual((status, r["garage"]["count"]), (200, 2), r)
        status, share = self.call("POST", "/api/save/garage/share", {"guid": guid})
        self.assertTrue(share["code"].startswith("STUMF1-"))
        status, parts = self.call("POST", "/api/save/garage/parts", {"guid": guid})
        self.assertTrue(parts["slots"])
        status, bad = self.call("POST", "/api/save/garage", {"action": "add", "cars": [{"model": "aleutian"}]})
        self.assertEqual((status, bad["error"]), (400, "no_free_spot"))
        self.call("POST", "/api/save/undo")
        status, view = self.call("GET", "/api/save/garage")
        self.assertEqual(view["count"], 1)
        self.call("POST", "/api/save/close")

    def test_wardrobe_routes_and_undo(self):
        from synthetic_save import wardrobe_ids
        lucia = wardrobe_ids()[0]
        status, _ = self.call("POST", "/api/save/open?name=SARC0003", asav())
        self.assertEqual(status, 200)
        status, view = self.call("GET", "/api/save/wardrobe")
        self.assertEqual(status, 200, view)
        self.assertEqual(view["characters"][0]["owned"]["clothing"], 2)
        status, cat = self.call("POST", "/api/save/wardrobe/catalogue", {"who": "lucia", "kind": "clothing", "q": ""})
        self.assertTrue(cat["items"])
        status, r = self.call("POST", "/api/save/wardrobe", {"action": "add", "who": "lucia",
                                                              "ids": ["%08x" % lucia["garments"][2]]})
        self.assertEqual(status, 200, r)
        self.assertEqual(r["wardrobe"]["characters"][0]["owned"]["clothing"], 3)
        status, r = self.call("POST", "/api/save/wardrobe", {"action": "tattoos", "who": "lucia",
                                                              "add": ["%08x" % lucia["tattoos"][0]]})
        self.assertEqual(len(r["wardrobe"]["characters"][0]["tattoos"]), 2)
        status, w = self.call("POST", "/api/save/wardrobe/wearable", {"who": "lucia"})
        self.assertEqual(len(w["items"]), 3)
        status, bad = self.call("POST", "/api/save/wardrobe", {"action": "barber", "who": "lucia", "kind": "beard",
                                                                "item": "00000000"})
        self.assertEqual(status, 400)
        self.call("POST", "/api/save/undo")
        self.call("POST", "/api/save/undo")
        status, view = self.call("GET", "/api/save/wardrobe")
        self.assertEqual(view["characters"][0]["owned"]["clothing"], 2)
        self.call("POST", "/api/save/close")

    def test_playas_and_undress_routes(self):
        import playas_save
        status, _ = self.call("POST", "/api/save/open?name=SARC0003", asav(body=playas_save.jsav()))
        self.assertEqual(status, 200)
        status, v = self.call("GET", "/api/save/playas")
        self.assertEqual((status, v["available"], v["wearing"]), (200, True, None), v)
        status, bad = self.call("POST", "/api/save/playas", {"action": "wear", "look": "vicki"})
        self.assertEqual((status, bad.get("error")), (400, "experimental_off"), bad)
        status, r = self.call("POST", "/api/save/playas", {"action": "wear", "look": "vicki", "experimental": True})
        self.assertEqual(status, 200, r)
        self.assertEqual((r["playas"]["wearing"], r["playas"]["kept"]), ("vicki", True))
        status, r = self.call("POST", "/api/save/playas", {"action": "putback"})
        self.assertEqual((status, r["playas"]["wearing"]), (200, None), r)
        status, r = self.call("POST", "/api/save/wardrobe", {"action": "undress", "who": "jason", "experimental": True})
        self.assertEqual(status, 200, r)
        self.assertGreaterEqual(r["removed"], 1)
        for _ in range(3):
            self.call("POST", "/api/save/undo")
        status, v = self.call("GET", "/api/save/playas")
        self.assertIsNone(v["wearing"])
        self.call("POST", "/api/save/close")

    def test_bank_gear_character_routes_and_undo(self):
        status, _ = self.call("POST", "/api/save/open?name=SARC0003", asav())
        self.assertEqual(status, 200)
        status, b = self.call("GET", "/api/save/bank")
        self.assertEqual((status, b["characters"][0]["checking"]["value"]), (200, 5000), b)
        status, r = self.call("POST", "/api/save/bank", {"action": "checking", "character": 0, "amount": 300000, "tier": 2})
        self.assertEqual(status, 200, r)
        self.assertEqual(r["bank"]["characters"][0]["checking"]["value"], 300000)
        self.assertEqual(r["summary"]["changes"][-1]["label"], "Bank")
        status, bad = self.call("POST", "/api/save/bank", {"action": "checking", "character": 0, "amount": -5})
        self.assertEqual(status, 400)
        status, g = self.call("GET", "/api/save/gear")
        self.assertEqual(status, 200, g)
        gun = g["characters"][0]["guns"][0]["gun"]
        status, det = self.call("POST", "/api/save/gear/gun", {"character": 0, "gun": gun})
        self.assertEqual((status, det["gun"]), (200, gun), det)
        status, r = self.call("POST", "/api/save/gear", {"action": "discover", "character": 0})
        self.assertEqual(status, 200, r)
        self.assertIn("compendium", r)
        status, c = self.call("GET", "/api/save/character")
        self.assertEqual(status, 200, c)
        status, r = self.call("POST", "/api/save/character", {"action": "bar", "who": "lucia", "bar": "health", "value": 100})
        self.assertEqual(status, 200, r)
        self.assertEqual(r["character"]["people"][0]["bars"][0]["value"], 100)
        status, bad = self.call("POST", "/api/save/character", {"action": "bar", "who": "lucia", "bar": "health", "value": 500})
        self.assertEqual(status, 400)
        self.call("POST", "/api/save/undo")
        status, c = self.call("GET", "/api/save/character")
        self.assertEqual(c["people"][0]["bars"][0]["value"], 60)
        self.call("POST", "/api/save/undo")
        status, b = self.call("GET", "/api/save/bank")
        self.assertEqual(b["characters"][0]["checking"]["value"], 5000)
        self.call("POST", "/api/save/close")

    def test_parity_routes(self):
        status, _ = self.call("POST", "/api/save/open?name=SARC0003", asav())
        self.assertEqual(status, 200)
        status, b = self.call("GET", "/api/save/body")
        self.assertEqual((status, len(b["characters"])), (200, 2), b)
        status, bad = self.call("POST", "/api/save/body", {"action": "set", "who": "lucia", "shape": {"x": 1},
                                                           "experimental": True})
        self.assertEqual(status, 400)
        status, w = self.call("GET", "/api/save/world")
        self.assertEqual(status, 200, w)
        self.assertIn("clock", w["errors"])
        status, r = self.call("POST", "/api/save/world", {"jason": {"profile": "professional"}, "experimental": True})
        self.assertEqual(status, 200, r)
        self.assertEqual(r["world"]["characters"][1]["profile"], 4.0)
        self.assertEqual(r["summary"]["changes"][-1]["label"], "World")
        status, r = self.call("POST", "/api/save/character", {"action": "maxStats", "experimental": True})
        self.assertEqual(status, 200, r)
        self.assertGreater(r["raised"], 0)
        status, r = self.call("POST", "/api/save/character", {"action": "repairBody", "who": "lucia"})
        self.assertEqual(status, 200, r)
        status, r = self.call("POST", "/api/save/garage", {"action": "plates", "plate": "ABC 123"})
        self.assertEqual(status, 200, r)
        self.assertIn("skipped", r)
        self.assertIn("garage", r)
        status, r = self.call("POST", "/api/save/garage", {"action": "plates", "plate": "TOO LONG1"})
        self.assertEqual(status, 400, r)
        self.call("POST", "/api/save/close")


if __name__ == "__main__":
    unittest.main()
