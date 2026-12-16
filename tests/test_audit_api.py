"""Regression tests for the local API: bad input, locking of the open save, undo and redo, finished jobs."""
import json
import os
import socket
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from unittest import mock

_TMP = tempfile.mkdtemp()
os.environ.setdefault("XDG_DATA_HOME", _TMP)
os.environ.pop("LOCALAPPDATA", None)

import synthetic_save as ss  # noqa: E402

from xboxlab import server  # noqa: E402
from xboxlab.save import arsenal, jsav as jsav_mod  # noqa: E402
from xboxlab.save.session import SaveSession  # noqa: E402


class _Http(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.serve(0)
        cls.port = cls.httpd.server_address[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.saved_load = server.STATE.keys.load
        server.STATE.keys.load = lambda: ss.test_keys()

    @classmethod
    def tearDownClass(cls):
        server.STATE.keys.load = cls.saved_load
        cls.httpd.shutdown()

    def tearDown(self):
        server.STATE.session = None
        server.STATE.cloud_download = None

    def call(self, method, path, body=None, raw=False):
        headers = {"X-STUMF-Token": server.STATE.token}
        data = body if isinstance(body, bytes) or body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.base + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                payload = response.read()
                return response.status, (payload, response.headers) if raw else json.loads(payload)
        except urllib.error.HTTPError as err:
            text = err.read()
            try:
                return err.code, json.loads(text or b"{}")
            except ValueError:
                return err.code, {"raw": text.decode(errors="replace")}

    def open(self, raw=None, name="SARC0003"):
        status, summary = self.call("POST", "/api/save/open?name=" + urllib.parse.quote(name), raw or ss.asav())
        self.assertEqual(status, 200, summary)
        return summary

    def texts(self):
        return [s.text for s in server.STATE.session.doc.sections]


class BadInputTests(_Http):
    def test_non_object_json_body_is_a_bad_request(self):
        self.open()
        before = self.texts()
        routes = ["/api/save/arsenal", "/api/save/garage", "/api/save/wardrobe", "/api/save/bank", "/api/save/gear",
                  "/api/save/character", "/api/save/completion", "/api/save/playas", "/api/save/cheats",
                  "/api/save/gyms", "/api/save/gear/gun", "/api/save/garage/parts", "/api/save/wardrobe/catalogue",
                  "/api/pick", "/api/research/experiment", "/api/save/stat", "/api/save/tree"]
        for route in routes:
            for body in (b"[]", b"null", b"1", b'"x"', b"{not json"):
                status, reply = self.call("POST", route, body)
                self.assertEqual((status, reply.get("error")), (400, "bad_request"), (route, body, reply))
        self.assertEqual(self.texts(), before)

    def test_rows_and_sections_out_of_range_are_bad_requests(self):
        self.open()
        before = self.texts()
        for route, body in (("/api/save/quantity", {"character": 0, "row": 99999, "quantity": 1}),
                            ("/api/save/quantity", {"character": 9, "row": 0, "quantity": 1}),
                            ("/api/save/quantity", {"character": -1, "row": 0, "quantity": 1}),
                            ("/api/save/raw", {"section": 999, "path": [0], "value": 1}),
                            ("/api/save/raw", {"section": -1, "path": [0], "value": 1}),
                            ("/api/save/tree", {"section": 999, "path": []}),
                            ("/api/save/tree", {"section": -1, "path": []})):
            status, reply = self.call("POST", route, body)
            self.assertEqual(status, 400, (route, body, reply))
        self.assertEqual(self.texts(), before)
        self.assertEqual(server.STATE.session.history, [])

    def test_unknown_character_is_refused(self):
        self.open()
        before = self.texts()
        offered = arsenal.catalog()["offered"]["lucia"][:1]
        for route, body in (("/api/save/cash", {"character": -1, "amount": 100}),
                            ("/api/save/cash", {"character": 2, "amount": 100}),
                            ("/api/save/account", {"character": -1, "kind": "savings", "amount": 10}),
                            ("/api/save/account", {"character": 5, "kind": "stash", "amount": 10}),
                            ("/api/save/arsenal", {"character": 7, "kind": "guns", "items": offered}),
                            ("/api/save/arsenal", {"character": -1, "kind": "guns", "items": offered}),
                            ("/api/save/arsenal", {"character": 2, "kind": "ammo", "items": ["x"]}),
                            ("/api/save/gear/gun", {"character": 3, "gun": "x"})):
            status, reply = self.call("POST", route, body)
            self.assertEqual((status, reply.get("error")), (400, "bad_request"), (route, body, reply))
        self.assertEqual(self.texts(), before)

    def test_list_items_of_the_wrong_type_are_bad_requests(self):
        self.open()
        before = self.texts()
        for route, body in (("/api/save/garage", {"action": "add", "cars": [None]}),
                            ("/api/save/garage", {"action": "add", "cars": [["buffalo"]]}),
                            ("/api/save/garage", {"action": "edit", "edits": [None]}),
                            ("/api/save/garage", {"action": "properties", "ids": [None]}),
                            ("/api/save/garage", {"action": "edition", "keys": [{}]}),
                            ("/api/save/arsenal", {"character": 0, "kind": "guns", "items": [None]}),
                            ("/api/save/arsenal", {"character": 0, "kind": "finishes", "items": [1]}),
                            ("/api/save/arsenal", {"character": 0, "kind": "legendary", "items": [None]}),
                            ("/api/save/arsenal", {"character": 0, "kind": "guns", "items": "weaponspec_x"}),
                            ("/api/save/gyms", {"ids": [None]}),
                            ("/api/save/cheats", {"ids": [None]})):
            status, reply = self.call("POST", route, body)
            self.assertEqual((status, reply.get("error")), (400, "bad_request"), (route, body, reply))
        self.assertEqual(self.texts(), before)

    def test_export_platform_and_filename_are_checked(self):
        self.open(ss.jsav(), name='odd"name\r\nX-Evil: 1.jsav')
        status, reply = self.call("GET", "/api/save/export?platform=bogus")
        self.assertEqual((status, reply.get("error")), (400, "bad_platform"))
        status, (payload, headers) = self.call("GET", "/api/save/export?platform=jsav", raw=True)
        self.assertEqual(status, 200)
        disposition = headers["Content-Disposition"]
        self.assertIsNone(headers.get("X-Evil"))
        self.assertNotIn("\r", disposition)
        self.assertNotIn("\n", disposition)
        self.assertEqual(disposition.count('"'), 2, disposition)

    def _raw_request(self, length_header):
        with socket.create_connection(("127.0.0.1", self.port), timeout=5) as sock:
            sock.sendall((f"POST /api/save/close HTTP/1.1\r\nHost: 127.0.0.1\r\nX-STUMF-Token: {server.STATE.token}\r\n"
                          f"Content-Length: {length_header}\r\nConnection: close\r\n\r\n").encode())
            data = b""
            while True:
                chunk = sock.recv(65536)
                if not chunk:
                    break
                data += chunk
        return data

    def test_bad_content_length_is_refused(self):
        for value in ("-5", "abc"):
            reply = self._raw_request(value)
            self.assertTrue(reply.startswith(b"HTTP/1.0 400") or reply.startswith(b"HTTP/1.1 400"), (value, reply[:80]))


class LockingTests(_Http):
    def test_session_routes_wait_for_an_edit_in_progress(self):
        self.open()
        results = []
        server.STATE.lock.acquire()
        try:
            worker = threading.Thread(target=lambda: results.append(self.call("GET", "/api/save/summary")))
            worker.start()
            worker.join(0.3)
            self.assertTrue(worker.is_alive(), "a view was read while an edit held the save")
        finally:
            server.STATE.lock.release()
        worker.join(10)
        self.assertEqual(results[0][0], 200)

    def test_edit_reply_uses_the_session_it_edited(self):
        self.open()
        session = server.STATE.session
        real = session.edit_cash

        def edit_then_close(*args):
            out = real(*args)
            server.STATE.session = None  # another request closed the save meanwhile
            return out

        with mock.patch.object(session, "edit_cash", edit_then_close):
            result = server.ROUTES[("POST", "/api/save/cash")]({}, json.dumps({"character": 0, "amount": 1234}).encode())
        self.assertEqual(result["summary"]["balances"]["Lucia"]["cash"], 1234)


class UndoRedoTests(_Http):
    def test_redo_after_undo(self):
        self.open()
        start = self.texts()
        status, r = self.call("POST", "/api/save/cash", {"character": 0, "amount": 4321})
        self.assertEqual(status, 200, r)
        edited = self.texts()
        status, summary = self.call("POST", "/api/save/undo")
        self.assertEqual((status, summary["changes"], summary["redo"]), (200, [], 1))
        self.assertEqual(self.texts(), start)
        status, summary = self.call("POST", "/api/save/redo")
        self.assertEqual(status, 200, summary)
        self.assertEqual(len(summary["changes"]), 1)
        self.assertEqual(summary["redo"], 0)
        self.assertEqual(self.texts(), edited)
        self.assertEqual(summary["balances"]["Lucia"]["cash"], 4321)
        # a new edit after an undo drops what could be redone
        self.call("POST", "/api/save/undo")
        self.call("POST", "/api/save/cash", {"character": 0, "amount": 99})
        status, summary = self.call("POST", "/api/save/redo")
        self.assertEqual(status, 200)
        self.assertEqual(summary["balances"]["Lucia"]["cash"], 99)
        self.assertEqual(summary["redo"], 0)

    def test_revert_drops_redo(self):
        self.open()
        self.call("POST", "/api/save/cash", {"character": 0, "amount": 4321})
        self.call("POST", "/api/save/undo")
        status, summary = self.call("POST", "/api/save/revert")
        self.assertEqual((status, summary["redo"]), (200, 0))

    def test_noop_edits_are_not_recorded(self):
        session = SaveSession(ss.asav(), "x", ss.test_keys())
        stats = session.stats()
        row = next(r for r in stats if r["type"] == "int64" and not r["protected"])
        session.edit_stat(row["group"], row["row"], row["value"], None)
        self.assertEqual(session.history, [])
        index = session.doc.index_of(jsav_mod.SEC_STATS)
        path = [jsav_mod.CODE_BLOCK, f"$0x{jsav_mod.SEC_STATS:08x}", row["group"], "$0x450ce2f0", row["row"]]
        if isinstance(session.doc.sections[index].json()[path[0]][path[1]][row["group"]]["$0x450ce2f0"], dict):
            path.insert(-1, "$data")
        session.edit_raw(index, path, row["value"], None)
        self.assertEqual(session.history, [])


class JobTests(unittest.TestCase):
    def test_finished_jobs_do_not_pile_up(self):
        state = server.AppState()
        events = []
        for _ in range(server.MAX_JOBS + 40):
            done = threading.Event()
            events.append(done)
            state.run_job("t", lambda job, done=done: done.set())
        for done in events:
            self.assertTrue(done.wait(10))
        for job in list(state.jobs.values()):
            for _ in range(200):
                if job.done:
                    break
                threading.Event().wait(0.01)
        state.run_job("last", lambda job: None)
        self.assertLessEqual(len(state.jobs), server.MAX_JOBS)


if __name__ == "__main__":
    unittest.main()
