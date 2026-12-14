import json
import re
import unittest
from urllib.parse import parse_qs, unquote, urlsplit

from xboxlab.xbox import cloud
from xboxlab.xbox.cloud import CloudError, Reply, XboxCloud


class FakeXbox:
    """In-memory Connected Storage good enough to exercise STUMF's download/upload protocol."""

    xuid = "2533274800000000"
    gamertag = "TestTag"

    def __init__(self):
        self.objects = {"A1": b"old data", "A2": b"old header"}
        self.containers = {"SARC0003": {"atoms": {"Save Game Data": "A1,binary", "Save Game Header": "A2,binary"},
                                        "etag": '"1"', "display": "Chapter 3"}}
        self.pending = {}
        self.blocks = {}
        self.locked = False
        self.calls = []

    def signed(self, method, url, headers, body=None):
        self.calls.append((method, url))
        if "titlehub" in url:
            return Reply(200, {}, json.dumps({"titles": [{"serviceConfigId": cloud.GTA6_SCID}]}).encode())
        root = cloud.STORAGE.format(xuid=self.xuid, scid=cloud.GTA6_SCID)
        assert url.startswith(root), url
        rest = url[len(root):]
        path, _, query = rest.partition("?")
        if method == "GET" and path == "":
            blobs = [{"fileName": n + ",savedGame", "displayName": c["display"], "size": 10} for n, c in
                     self.containers.items()]
            return Reply(200, {}, json.dumps({"blobs": blobs}).encode())
        if method == "PUT" and path == "/lock":
            self.locked = True
            return Reply(200, {}, b"{}")
        if method == "DELETE" and path == "/lock":
            self.locked = False
            return Reply(204, {}, b"")
        m = re.fullmatch(r"/(SARC\d{4}),savedGame", unquote(path))
        if method == "GET" and m:
            c = self.containers[m.group(1)]
            return Reply(200, {"etag": c["etag"]}, json.dumps({"atoms": c["atoms"]}).encode())
        m = re.fullmatch(r"/([A-Z0-9-]+),binary", unquote(path))
        if method == "GET" and m:
            return Reply(200, {}, self.objects[m.group(1)])
        m = re.fullmatch(r"/atoms/([A-F0-9-]+)", path)
        if method == "POST" and m:
            assert self.locked
            atom = m.group(1)
            if "commit=true" in query:
                ids = json.loads(body)["blockIds"]
                self.objects[atom] = b"".join(self.blocks.pop((atom, i)) for i in ids)
                return Reply(201, {}, b"")
            return Reply(200, {}, json.dumps({"blobUri": f"https://acct.blob.core.windows.net/c/{atom}?sig=x"}).encode())
        m = re.fullmatch(r"/savedgames/(SARC\d{4})", path)
        if method == "PUT" and m:
            c = self.containers[m.group(1)]
            if headers.get("If-Match") != c["etag"]:
                return Reply(412, {}, b"")
            c["atoms"] = {a["name"]: a["atom"] + ",binary" for a in json.loads(body)["atoms"]}
            c["etag"] = '"%d"' % (int(c["etag"].strip('"')) + 1)
            return Reply(200, {}, b"")
        return Reply(404, {}, b"")

    def blob_put(self, url, data, headers):
        parts = urlsplit(url)
        atom = parts.path.rsplit("/", 1)[1]
        self.blocks[(atom, parse_qs(parts.query)["blockid"][0])] = data
        return 201

    def close(self):
        pass


class XboxCloudTests(unittest.TestCase):
    def test_list_download_upload_verify(self):
        fake = FakeXbox()
        xc = XboxCloud(fake)
        saves = xc.list_saves()
        self.assertEqual([s.slot for s in saves], ["SARC0003"])
        download = xc.download(saves[0])
        self.assertEqual(download.files["Save Game Data"], b"old data")
        result = xc.upload(download, {"Save Game Data": b"new data!", "Save Game Header": b"new header"})
        self.assertTrue(result["verified"])
        self.assertFalse(fake.locked)
        fresh = xc.download(xc.list_saves()[0])
        self.assertEqual(fresh.files["Save Game Data"], b"new data!")

    def test_refuses_when_cloud_changed(self):
        fake = FakeXbox()
        xc = XboxCloud(fake)
        download = xc.download(xc.list_saves()[0])
        fake.containers["SARC0003"]["etag"] = '"9"'
        with self.assertRaises(CloudError) as caught:
            xc.upload(download, {"Save Game Data": b"x"})
        self.assertEqual(caught.exception.code, "cloud_changed")
        self.assertFalse(fake.locked)
        self.assertEqual(fake.objects["A1"], b"old data")

    def test_refuses_unknown_files_and_untrusted_hosts(self):
        fake = FakeXbox()
        xc = XboxCloud(fake)
        download = xc.download(xc.list_saves()[0])
        with self.assertRaises(CloudError):
            xc.upload(download, {"evil": b"x"})
        with self.assertRaises(CloudError):
            cloud._blob_put("https://example.com/upload", b"x", {})

    def test_non_windows_broker_is_refused_cleanly(self):
        import sys
        if sys.platform == "win32":
            self.skipTest("Windows")
        with self.assertRaises(CloudError) as caught:
            cloud.BrokerTransport()
        self.assertEqual(caught.exception.code, "windows_only")


class OriginalsTests(unittest.TestCase):
    """Put the originals back: restore points from pulls, marked by sends, restored through the guarded upload."""

    def setUp(self):
        import tempfile
        from pathlib import Path
        self.tmp = tempfile.TemporaryDirectory()
        self.vault = Path(self.tmp.name)
        self.fake = FakeXbox()
        self.xc = XboxCloud(self.fake)

    def tearDown(self):
        self.tmp.cleanup()

    def pull_and_send(self):
        from xboxlab.xbox import originals
        download = self.xc.download(self.xc.list_saves()[0])
        point = originals.record(self.vault, download.save, download.files, self.fake.xuid)
        sent = {"Save Game Data": b"edited!", "Save Game Header": b"edited header"}
        self.xc.upload(download, sent)
        originals.mark_sent(self.vault, point["id"], sent)
        return point

    def cloud_files(self):
        return self.xc.download(self.xc.list_saves()[0]).files

    def test_restore_after_send(self):
        from xboxlab.xbox import originals
        point = self.pull_and_send()
        self.assertEqual(self.cloud_files()["Save Game Data"], b"edited!")
        listed = originals.points(self.vault, "SARC0003", self.fake.xuid)
        self.assertEqual(len(listed), 1)
        self.assertTrue(listed[0]["sentOver"] and listed[0]["verified"] and listed[0]["thisAccount"])
        self.assertNotIn(self.fake.xuid, (self.vault / "cloud-originals" / f"{point['id']}.json").read_text())
        result = originals.restore(self.xc, self.vault, point["id"], self.fake.xuid)
        self.assertTrue(result["verified"])
        self.assertFalse(self.fake.locked)
        self.assertEqual(self.cloud_files(), {"Save Game Data": b"old data", "Save Game Header": b"old header"})
        listed = originals.points(self.vault, "SARC0003", self.fake.xuid)
        before = next(p for p in listed if p["id"] == result["backupPoint"])
        self.assertEqual(before["kind"], "before")
        self.assertTrue(before["sentOver"] and before["stumfEdit"])
        again = originals.restore(self.xc, self.vault, point["id"], self.fake.xuid)
        self.assertTrue(again["already"])

    def test_restore_refuses_other_account_and_damaged_backup(self):
        from xboxlab.xbox import originals
        point = self.pull_and_send()
        with self.assertRaises(CloudError) as caught:
            originals.restore(self.xc, self.vault, point["id"], "2533274899999999")
        self.assertEqual(caught.exception.code, "other_account")
        backup = next(iter(json.loads((self.vault / "cloud-originals" / f"{point['id']}.json").read_text())["files"].values()))
        from pathlib import Path
        Path(backup["backup"]).write_bytes(b"tampered")
        with self.assertRaises(CloudError) as caught:
            originals.restore(self.xc, self.vault, point["id"], self.fake.xuid)
        self.assertEqual(caught.exception.code, "backup_damaged")
        self.assertEqual(self.cloud_files()["Save Game Data"], b"edited!")
        with self.assertRaises(CloudError):
            originals.restore(self.xc, self.vault, "../../etc", self.fake.xuid)

    def test_restore_refuses_when_cloud_changes_mid_way(self):
        from xboxlab.xbox import originals
        point = self.pull_and_send()
        real = self.xc.download

        def racing(save):
            result = real(save)
            self.fake.containers["SARC0003"]["etag"] = '"77"'  # the console saved in between
            return result

        self.xc.download = racing
        with self.assertRaises(CloudError) as caught:
            originals.restore(self.xc, self.vault, point["id"], self.fake.xuid)
        self.assertEqual(caught.exception.code, "cloud_changed")
        self.assertFalse(self.fake.locked)


class ServerXboxFlowTests(unittest.TestCase):
    """The app's own pull, send and Put the originals back, against the fake Xbox (no network, no broker)."""

    def test_pull_send_restore(self):
        import os
        import tempfile
        from pathlib import Path
        os.environ.setdefault("XDG_DATA_HOME", tempfile.mkdtemp())
        os.environ.pop("LOCALAPPDATA", None)
        from synthetic_save import asav, test_keys
        from xboxlab import server
        from xboxlab.save import container
        fake = FakeXbox()
        original = asav()
        fake.objects["A1"] = original
        fake.objects["A2"] = container.xbox_header_blob(original)
        state = server.STATE
        saved = (state.cloud, state.transport, state.vault_root, state.keys.load, state.session)
        tmp = tempfile.TemporaryDirectory()
        try:
            state.vault_root = Path(tmp.name)
            state.keys.load = lambda: test_keys()
            state.cloud, state.transport = XboxCloud(fake), fake
            job = server.Job("t")
            server.xbox_download(job, "SARC0003,savedGame")
            self.assertTrue(state.cloud_point)
            state.session.edit_cash(0, 12345)
            server.xbox_upload(server.Job("t"))
            pulled_now = state.cloud.download(state.cloud.list_saves()[0]).files["Save Game Data"]
            self.assertNotEqual(pulled_now, original)
            listed = server.ROUTES[("GET", "/api/xbox/originals")]({"slot": ["SARC0003"]}, b"")["points"]
            self.assertTrue(listed[0]["sentOver"])
            started = server.ROUTES[("POST", "/api/xbox/restore")]({}, json.dumps({"id": listed[0]["id"]}).encode())
            import time
            job = state.jobs[started["id"]]
            for _ in range(200):
                if job.done:
                    break
                time.sleep(0.02)
            self.assertIsNone(job.error, job.error)
            self.assertTrue(job.result["verified"])
            self.assertIsNone(state.cloud_download)  # the open edited copy must be pulled again before a send
            self.assertEqual(state.cloud.download(state.cloud.list_saves()[0]).files["Save Game Data"], original)
        finally:
            state.cloud, state.transport, state.vault_root, state.keys.load, state.session = saved
            state.cloud_download = None
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()
