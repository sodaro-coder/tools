"""The update step never installs a staged build that isn't newer."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from xboxlab import update


class UpdateApplyTests(unittest.TestCase):
    def test_apply_refuses_a_staged_build_that_is_not_newer(self):
        root = Path(tempfile.mkdtemp())
        folder = update.staging_dir(root)
        folder.mkdir(parents=True)
        staged = folder / update.STAGED_NAME
        staged.write_bytes(b"old build")
        (folder / update.MANIFEST).write_text(json.dumps({"version": "v1.0.0", "file": update.STAGED_NAME,
                                                          "sha256": hashlib.sha256(b"old build").hexdigest()}))

        def never(*args):
            self.fail("must not run")

        with mock.patch.object(update, "_windows", lambda: True), mock.patch.object(sys, "frozen", True, create=True):
            with self.assertRaises(update.UpdateError) as ctx:
                update.apply(root=root, launch=never, exit_after=never, current="1.11.0")
        self.assertEqual(ctx.exception.code, "not_newer")
        self.assertFalse(staged.exists())


if __name__ == "__main__":
    unittest.main()
