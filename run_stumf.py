"""PyInstaller-safe entry point for STUMF's Mods for Xbox."""
from __future__ import annotations

import sys


def self_test() -> int:
    """Import every feature and run a full synthetic encrypt/decrypt round trip without opening a window."""
    import os
    import struct

    from xboxlab import __version__  # noqa: F401
    from xboxlab import server  # noqa: F401
    from xboxlab.save import container
    from xboxlab.save.crypto import aes_ctr
    from xboxlab.save.names import stats

    keys = container.SaveKeys(os.urandom(32), os.urandom(16), tuple(range(1, 9)), tuple(range(9, 17)))
    sample = b"JSAV" + struct.pack("<3I", 3, 1, 0) + struct.pack("<5I", 1, 1, 0, 36, 2) + b"{}" + bytes(12)
    assert container.lz4_decompress(container.lz4_compress(sample * 50), len(sample) * 50) == sample * 50
    assert aes_ctr(keys.key, keys.counter, aes_ctr(keys.key, keys.counter, sample)) == sample
    assert stats() > 1000, "bundled name table missing"
    from xboxlab.save import garage
    assert len(garage.data()["models"]) > 300, "bundled garage data missing"
    from xboxlab.save import wardrobe
    assert len(wardrobe.data()["byId"]) > 5000 and len(wardrobe.data()["tattooById"]) > 700, "bundled wardrobe data missing"
    from xboxlab.save import completion
    cd = completion.data()
    assert len(cd["lines"]) == 35 and sum(l["weight"] for l in cd["lines"]) == 100, "bundled completion data missing"
    from xboxlab.save import character, gear
    assert len(gear.data()["parts"]) > 1000 and len(gear.data()["variants"]) > 100, "bundled gear data missing"
    assert len(character.data()["stats"]) >= 90, "bundled character data missing"
    from xboxlab.save import playas
    assert set(playas.data()["looks"]) >= {"vicki", "mandy"}, "bundled play-as data missing"
    assert ("POST", "/api/save/playas") in server.ROUTES
    from xboxlab import server_extras, update  # noqa: F401
    from xboxlab.save import diff, emulator, presets  # noqa: F401
    assert presets.story_start_kit()["characters"]["lucia"]["guns"], "arsenal data missing for presets"
    assert emulator.fnv1a64("a") == "af63dc4c8601ec8c"
    assert ("POST", "/api/presets/apply") in server.ROUTES and ("POST", "/api/xbox/restore") in server.ROUTES
    assert ("POST", "/api/update/download") in server.ROUTES and ("POST", "/api/update/apply") in server.ROUTES
    assert update.allowed_url("https://github.com/x") and not update.allowed_url("http://github.com/x")
    import re
    from pathlib import Path
    import xboxlab
    pkg = Path(xboxlab.__file__).parent
    page = (pkg / "web/index.html").read_text(encoding="utf-8")
    # every script, stylesheet and font the page and its stylesheet load must be bundled
    web_assets = re.findall(r'(?:src|href)="([^"#:]+)"', page)
    web_assets += re.findall(r"url\(([^)\"':]+)\)", (pkg / "web/app.css").read_text(encoding="utf-8"))
    assert "ui.js" in web_assets and "app.js" in web_assets and "playas.js" in web_assets, "web page scripts missing"
    for asset in [f"web/{a}" for a in web_assets] + ["data/garage.json", "data/gear.json", "data/character.json", "data/completion.json",
                                                     "data/wardrobe.json.gz", "data/playas.json.gz", "xbox/broker.ps1", "xbox/launch.ps1"]:
        assert (pkg / asset).is_file(), asset
    return 0


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        raise SystemExit(self_test())
    from xboxlab.app import main
    main()
