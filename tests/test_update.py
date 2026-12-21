"""One-click update: download, checksum, staging, the restart helper and the routes. No network: every fetch is faked."""
import hashlib
import io
import json
import os
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

_TMP = tempfile.mkdtemp()
os.environ.setdefault("XDG_DATA_HOME", _TMP)
os.environ.pop("LOCALAPPDATA", None)

from xboxlab import server, server_extras, update  # noqa: E402

EXE = b"MZ" + b"stumf new build " * 4096
DL = "https://github.com/sodaro-coder/Sodaros-Save-Editor-GTA6-Xbox/releases/download/v9.9.0/"


def release(exe_url=DL + update.EXE_NAME, sha_url=DL + update.EXE_NAME + ".sha256", **kw):
    body = {"tag_name": "v9.9.0", "html_url": "https://github.com/sodaro-coder/Sodaros-Save-Editor-GTA6-Xbox/releases/tag/v9.9.0",
            "draft": False, "prerelease": False,
            "assets": [{"name": update.EXE_NAME, "size": len(EXE), "browser_download_url": exe_url},
                       {"name": update.EXE_NAME + ".sha256", "size": 90, "browser_download_url": sha_url}]}
    body.update(kw)
    return lambda url: json.dumps(body).encode()


def files(sha_text=None, exe=EXE):
    sha_text = sha_text if sha_text is not None else f"{hashlib.sha256(exe).hexdigest()}  {update.EXE_NAME}\n".encode()
    seen = []

    def stream(url, limit):
        seen.append(url)
        data = sha_text if url.endswith(".sha256") else exe
        for i in range(0, len(data), 1000):
            yield data[i:i + 1000]
    stream.seen = seen
    return stream


class AllowListTests(unittest.TestCase):
    def test_hosts(self):
        for ok in ("https://github.com/a", "https://api.github.com/a", "https://objects.githubusercontent.com/a",
                   "https://release-assets.githubusercontent.com/a?sig=1", "https://GitHub.com/a"):
            self.assertTrue(update.allowed_url(ok), ok)
        for bad in ("http://github.com/a", "https://evil.example/a", "https://github.com.evil.example/a",
                    "https://evilgithub.com/a", "https://user:pw@github.com/a", "https://github.com:8443/a",
                    "ftp://github.com/a", "file:///C:/x.exe", "", "https://github.com:bad/a"):
            self.assertFalse(update.allowed_url(bad), bad)

    def test_download_refuses_other_hosts(self):
        for exe_url, sha_url in (("https://evil.example/x.exe", DL + "x.sha256"),
                                 (DL + update.EXE_NAME, "http://github.com/x.sha256")):
            with tempfile.TemporaryDirectory() as tmp, self.assertRaises(update.UpdateError) as ctx:
                stream = files()
                update.download(release(exe_url, sha_url), stream, root=Path(tmp), current="1.0.0")
            self.assertEqual(ctx.exception.code, "bad_host")
            self.assertEqual(stream.seen, [])

    def test_redirect_to_other_host_refused(self):
        handler = update._AllowListRedirect()
        req = urllib.request.Request(DL + update.EXE_NAME)
        with self.assertRaises(update.UpdateError) as ctx:
            handler.redirect_request(req, None, 302, "Found", {}, "https://evil.example/x.exe")
        self.assertEqual(ctx.exception.code, "bad_host")
        follow = handler.redirect_request(req, None, 302, "Found", {}, "https://release-assets.githubusercontent.com/x")
        self.assertEqual(follow.full_url, "https://release-assets.githubusercontent.com/x")

    def test_stream_checks_final_url_and_size(self):
        with self.assertRaises(update.UpdateError) as ctx:
            next(iter(update._stream("http://github.com/x", 10)))
        self.assertEqual(ctx.exception.code, "bad_host")

        class Reply(io.BytesIO):
            def __init__(self, data, url):
                super().__init__(data)
                self.url = url

            def geturl(self):
                return self.url

        def opener(data, url):
            fake = mock.Mock()
            fake.open = lambda request, timeout: Reply(data, url)
            return mock.patch.object(urllib.request, "build_opener", return_value=fake)

        with opener(b"x", "https://evil.example/x"), self.assertRaises(update.UpdateError) as ctx:
            list(update._stream(DL + "a", 10))
        self.assertEqual(ctx.exception.code, "bad_host")
        with opener(b"x" * 20, DL + "a"), self.assertRaises(update.UpdateError) as ctx:
            list(update._stream(DL + "a", 10))
        self.assertEqual(ctx.exception.code, "too_large")
        with opener(b"hello", DL + "a"):
            self.assertEqual(b"".join(update._stream(DL + "a", 10)), b"hello")

        def offline(*a, **k):
            raise urllib.error.URLError("down")
        fake = mock.Mock()
        fake.open = offline
        with mock.patch.object(urllib.request, "build_opener", return_value=fake), \
                self.assertRaises(update.UpdateError) as ctx:
            list(update._stream(DL + "a", 10))
        self.assertEqual(ctx.exception.code, "offline")


class DownloadTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_successful_staging(self):
        seen = []
        r = update.download(release(), files(), root=self.root, current="1.0.0", progress=lambda d, t: seen.append(d))
        self.assertTrue(r["staged"])
        self.assertEqual(r["version"], "v9.9.0")
        self.assertEqual(r["sha256"], hashlib.sha256(EXE).hexdigest())
        self.assertFalse(r["canApply"])
        folder = update.staging_dir(self.root)
        self.assertEqual((folder / update.STAGED_NAME).read_bytes(), EXE)
        self.assertFalse((folder / (update.STAGED_NAME + ".part")).exists())
        manifest = json.loads((folder / update.MANIFEST).read_text())
        self.assertEqual(manifest["sha256"], r["sha256"])
        self.assertEqual(seen[-1], len(EXE))

    def test_checksum_mismatch_refused_and_cleaned(self):
        bad = f"{'0' * 64}  {update.EXE_NAME}".encode()
        with self.assertRaises(update.UpdateError) as ctx:
            update.download(release(), files(bad), root=self.root, current="1.0.0")
        self.assertEqual(ctx.exception.code, "bad_checksum")
        self.assertEqual(list(update.staging_dir(self.root).iterdir()), [])

    def test_interrupted_download_cleaned(self):
        def broken(url, limit):
            if url.endswith(".sha256"):
                yield hashlib.sha256(EXE).hexdigest().encode()
                return
            yield EXE[:100]
            raise update.UpdateError("offline", "gone")
        with self.assertRaises(update.UpdateError):
            update.download(release(), broken, root=self.root, current="1.0.0")
        self.assertEqual(list(update.staging_dir(self.root).iterdir()), [])

    def test_checksum_file_forms(self):
        digest = hashlib.sha256(EXE).hexdigest()
        self.assertEqual(update.parse_sha256(digest.upper().encode() + b"\r\n", "a.exe"), digest)
        self.assertEqual(update.parse_sha256(f"\ufeff{digest} *a.exe".encode(), "a.exe"), digest)
        for bad in (b"", b"not a hash", f"{digest}  other.exe".encode(), b"\xff\xfe"):
            with self.assertRaises(update.UpdateError) as ctx:
                update.parse_sha256(bad, "a.exe")
            self.assertEqual(ctx.exception.code, "bad_checksum_file")

    def test_refusals(self):
        cases = [
            (lambda url: b'{"_none": true}', "no_release"),
            (release(tag_name="v1.0.0"), "not_newer"),
            (release(prerelease=True), "not_newer"),
            (release(assets=[]), "no_asset"),
            (release(assets=[{"name": update.EXE_NAME, "browser_download_url": DL + update.EXE_NAME}]), "no_checksum"),
        ]
        for fetch, code in cases:
            with self.assertRaises(update.UpdateError) as ctx:
                update.download(fetch, files(), root=self.root, current="1.0.0")
            self.assertEqual(ctx.exception.code, code)


class ApplyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def never(self, *args):
        self.fail("must not run")

    def test_refuses_when_not_frozen(self):
        with mock.patch.object(sys, "frozen", False, create=True):
            with self.assertRaises(update.UpdateError) as ctx:
                update.apply(root=self.root, launch=self.never, exit_after=self.never)
        self.assertEqual(ctx.exception.code, "not_frozen")
        self.assertFalse(update.can_self_replace())
        with mock.patch.object(sys, "frozen", True, create=True), mock.patch.object(update, "_windows", lambda: False):
            with self.assertRaises(update.UpdateError) as ctx:
                update.apply(root=self.root, launch=self.never, exit_after=self.never)
        self.assertEqual(ctx.exception.code, "not_frozen")

    def test_helper_script_when_frozen(self):
        update.download(release(), files(), root=self.root, current="1.0.0")
        launched, exited = [], []
        with mock.patch.object(update, "_windows", lambda: True), mock.patch.object(sys, "frozen", True, create=True):
            self.assertTrue(update.can_self_replace())
            r = update.apply(root=self.root, launch=lambda s, cwd: launched.append((s, cwd)),
                             exit_after=lambda: exited.append(1), executable=str(self.root / "app 100%" / update.EXE_NAME),
                             pid=4242)
        self.assertEqual(r, {"restarting": True, "version": "v9.9.0"})
        self.assertEqual(exited, [1])
        script, cwd = launched[0]
        self.assertEqual(script, update.staging_dir(self.root) / update.HELPER)
        self.assertEqual(cwd, (self.root / "app 100%").resolve())
        text = script.read_bytes().decode("utf-8")
        self.assertIn("\r\n", text)
        self.assertIn('set "PID=4242"', text)
        target = str((self.root / "app 100%" / update.EXE_NAME).resolve()).replace("%", "%%")
        self.assertIn(f'set "TARGET={target}"', text)
        self.assertIn(f'set "STAGED={(update.staging_dir(self.root) / update.STAGED_NAME).resolve()}"', text)
        self.assertIn('move /y "%TARGET%" "%TARGET%.old"', text)
        self.assertIn('move /y "%STAGED%" "%TARGET%"', text)
        self.assertIn('move /y "%TARGET%.old" "%TARGET%"', text)
        self.assertIn('start "" "%TARGET%"', text)
        self.assertLess(text.index(":wait"), text.index(":swap"))

    def test_apply_needs_a_good_staged_file(self):
        with mock.patch.object(update, "_windows", lambda: True), mock.patch.object(sys, "frozen", True, create=True):
            with self.assertRaises(update.UpdateError) as ctx:
                update.apply(root=self.root, launch=self.never, exit_after=self.never)
            self.assertEqual(ctx.exception.code, "not_staged")
            update.download(release(), files(), root=self.root, current="1.0.0")
            staged = update.staging_dir(self.root) / update.STAGED_NAME
            staged.write_bytes(b"tampered")
            with self.assertRaises(update.UpdateError) as ctx:
                update.apply(root=self.root, launch=self.never, exit_after=self.never)
            self.assertEqual(ctx.exception.code, "bad_checksum")
            self.assertFalse(staged.exists())

    def test_odd_path_refused(self):
        with self.assertRaises(update.UpdateError) as ctx:
            update.helper_script(1, Path("C:/a/b.exe"), Path('C:/a"&b/c.exe'))
        self.assertEqual(ctx.exception.code, "bad_path")


class UpdateRouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.serve(0)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()

    def call(self, method, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.base + path, data=data, method=method,
                                         headers={"X-STUMF-Token": server.STATE.token})
        try:
            with urllib.request.urlopen(request) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as err:
            return err.code, json.loads(err.read() or b"{}")

    def job(self, started):
        for _ in range(200):
            status, job = self.call("GET", f"/api/job?id={started['id']}")
            if job["done"]:
                return job
            time.sleep(0.02)
        self.fail("job never finished")

    def test_routes_need_the_token(self):
        request = urllib.request.Request(self.base + "/api/update/download", data=b"{}", method="POST")
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(request)
        self.assertEqual(ctx.exception.code, 403)

    def test_download_route(self):
        real = server_extras.update_download
        try:
            server_extras.update_download = lambda progress: progress(5, 10) or {"staged": True, "version": "v9.9.0"}
            status, started = self.call("POST", "/api/update/download")
            self.assertEqual(status, 200, started)
            job = self.job(started)
            self.assertIsNone(job["error"])
            self.assertEqual(job["result"]["version"], "v9.9.0")

            def mismatch(progress):
                raise update.UpdateError("bad_checksum", "nope")
            server_extras.update_download = mismatch
            job = self.job(self.call("POST", "/api/update/download")[1])
            self.assertEqual(job["error"]["code"], "bad_checksum")
        finally:
            server_extras.update_download = real

    def test_apply_route(self):
        with mock.patch.object(sys, "frozen", False, create=True):
            status, r = self.call("POST", "/api/update/apply")
        self.assertEqual(status, 400)
        self.assertEqual(r["error"], "not_frozen")
        real = server_extras.update_apply
        try:
            server_extras.update_apply = lambda exit_after: {"restarting": True, "version": "v9.9.0"}
            status, r = self.call("POST", "/api/update/apply")
            self.assertEqual((status, r["restarting"]), (200, True))
        finally:
            server_extras.update_apply = real

    def test_check_reports_self_update(self):
        real = server_extras.update_check
        try:
            server_extras.update_check = lambda: {"newer": True}
            status, r = self.call("POST", "/api/update/check", {"manual": True})
            self.assertEqual(status, 200)
            self.assertIs(r["selfUpdate"], False)
        finally:
            server_extras.update_check = real


if __name__ == "__main__":
    unittest.main()
