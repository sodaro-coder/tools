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


if __name__ == "__main__":
    unittest.main()
