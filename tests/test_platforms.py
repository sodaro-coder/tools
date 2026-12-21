"""1.9.0: save diff, presets, VIctory / Whiplash saves and the update check. Synthetic saves only, no network."""
import io
import json
import os
import struct
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from synthetic_save import asav, test_keys

from xboxlab.save import arsenal, container, diff, editors, emulator, presets
from xboxlab.save.jsav import EditError, JsavDocument
from xboxlab.save.session import SaveSession
from xboxlab import update


def session() -> SaveSession:
    return SaveSession(asav(), "SARC0003", test_keys())


def original(s: SaveSession) -> JsavDocument:
    return JsavDocument.parse(s.original_jsav)


class DiffTests(unittest.TestCase):
    def test_identical_saves_have_no_differences(self):
        s = session()
        result = diff.compare(original(s), s.doc)
        self.assertEqual(result["total"], 0)
        self.assertEqual(result["rows"], [])
        self.assertEqual(result["identicalSections"], len(s.doc.sections))

    def test_cash_edit_is_named(self):
        s = session()
        s.edit_cash(0, 9000)
        result = diff.compare(original(s), s.doc)
        self.assertEqual(result["counts"]["changed"], 3)
        whats = {r.get("what") for r in result["rows"]}
        self.assertIn("Lucia: Cash", whats)
        self.assertIn("Stat: moneyownednowpocket (Lucia)", whats)
        cash = next(r for r in result["rows"] if r.get("what") == "Lucia: Cash")
        self.assertEqual((cash["old"], cash["new"]), (1500, 9000))
        self.assertIn("Quantities", cash["names"])
        money = diff.money_summary(original(s), s.doc)
        row = next(m for m in money if m["who"] == "Lucia" and m["what"] == "Cash")
        self.assertEqual((row["left"], row["right"], row["same"]), (1500, 9000, False))

    def test_added_rows_query_and_limit(self):
        s = session()
        s.add_guns(0, ["weaponspec_pistol_service_default"])
        result = diff.compare(original(s), s.doc)
        self.assertGreater(result["counts"]["added"], 0)
        added = [r for r in result["rows"] if r["kind"] == "added"]
        self.assertTrue(any("pistol" in r.get("what", "").lower() for r in added))
        only = diff.compare(original(s), s.doc, query="weaponkit pistol")
        self.assertTrue(only["rows"])
        self.assertTrue(all("pistol" in r.get("what", "").lower() for r in only["rows"]))
        small = diff.compare(original(s), s.doc, limit=3)
        self.assertEqual(small["shown"], 3)
        self.assertTrue(small["truncated"])
        reverse = diff.compare(s.doc, original(s))
        self.assertEqual(reverse["counts"]["removed"], result["counts"]["added"])

    def test_value_hashes_get_names(self):
        s = session()
        s.add_ammo(0, ["smg"])
        result = diff.compare(original(s), s.doc, query="ammo_smg")
        self.assertTrue(any(r.get("newName") == "ammo_smg" for r in result["rows"]))


class PresetTests(unittest.TestCase):
    def test_story_start_kit_is_one_undoable_change(self):
        s = session()
        before = s.doc.to_bytes()
        result = s.apply_preset(presets.story_start_kit())
        self.assertTrue(result["changed"])
        self.assertEqual(len(s.history), 1)
        b = s.summary()["balances"]
        self.assertEqual(b["Lucia"]["cash"], editors.CASH_LIMIT)
        self.assertEqual(b["Jason"]["cash"], editors.CASH_LIMIT)
        self.assertEqual(b["Lucia"]["checking"]["spendable"], 100_000)
        self.assertTrue(any("Jason's checking" in x for x in result["skipped"]))
        offers = arsenal.offers(s.doc)
        for c in offers["characters"]:
            verified = [g for g in c["guns"] if not g["experimental"]]
            self.assertTrue(all(g["owned"] for g in verified), c["name"])
            standard = [a for a in c["ammo"] if a["tier"] == "standard"]
            self.assertTrue(all(a["owned"] for a in standard))
        pistol = next(r for r in arsenal.InventoryView(s.doc, 0).rows if r["item"] == arsenal.names.joaat("ammo_pistol")
                      and r["slot"] == arsenal.AMMO_SLOT)
        self.assertEqual(pistol["qty"], 100)  # topped up from 48 to a full load
        exported = s.build_container()
        jsav, _ = container.decode(exported, test_keys())
        self.assertEqual(jsav, s.doc.to_bytes())
        s.undo()
        self.assertEqual(s.doc.to_bytes(), before)

    def test_applying_twice_changes_nothing_more(self):
        s = session()
        s.apply_preset(presets.story_start_kit())
        again = s.apply_preset(presets.story_start_kit())
        self.assertFalse(again["changed"])
        self.assertEqual(len(s.history), 1)

    def test_presets_never_lower_money(self):
        s = session()
        s.edit_cash(0, 18000)
        result = s.apply_preset({"name": "Small", "characters": {"lucia": {"cash": 500, "checking": 1000}}})
        self.assertFalse(result["changed"])
        self.assertEqual(s.summary()["balances"]["Lucia"]["cash"], 18000)

    def test_amounts_are_clamped_to_the_save(self):
        s = session()
        s.apply_preset({"name": "Rich", "characters": {"lucia": {"cash": 999999, "savings": "max", "stash": 50000}}})
        b = s.summary()["balances"]["Lucia"]
        self.assertEqual(b["cash"], editors.CASH_LIMIT)
        self.assertEqual(b["savings"]["spendable"], b["savings"]["max"])
        self.assertEqual(b["stash"]["spendable"], b["stash"]["max"])

    def test_a_failed_step_leaves_the_save_untouched(self):
        s = session()
        before = s.doc.to_bytes()
        with mock.patch.object(editors, "set_cash", side_effect=EditError("verify_failed", "boom")):
            with self.assertRaises(EditError):
                s.apply_preset(presets.story_start_kit())
        self.assertEqual(s.doc.to_bytes(), before)
        self.assertEqual(s.history, [])

    def test_bad_presets_are_refused(self):
        for bad in ({}, {"name": "x", "characters": {}}, {"name": "x", "characters": {"lucia": {"guns": ["nope"]}}},
                    {"name": "x", "characters": {"lucia": {"ammo": ["laser"]}}},
                    {"name": "x", "characters": {"lucia": {"cash": -5}}},
                    {"name": "", "characters": {"lucia": {"cash": 5}}}):
            with self.assertRaises(EditError):
                presets.normalise(bad)

    def test_store_keeps_presets_on_this_pc(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = presets.PresetStore(Path(tmp))
            self.assertEqual([p["id"] for p in store.all()], [presets.BUILTIN_ID])
            a = store.save({"name": "Heist kit", "characters": {"jason": {"cash": "max", "ammo": ["smg"]}}})
            b = store.save({"name": "Heist kit", "characters": {"lucia": {"refillAmmo": True}}})
            self.assertNotEqual(a["id"], b["id"])
            self.assertTrue((Path(tmp) / "presets.json").is_file())
            self.assertEqual(len(store.all()), 3)
            renamed = store.save({**a, "name": "Heist kit v2"})
            self.assertEqual(renamed["id"], a["id"])
            self.assertEqual(store.get(a["id"])["name"], "Heist kit v2")
            self.assertTrue(store.delete(a["id"]))
            self.assertFalse(store.delete(a["id"]))
            with self.assertRaises(EditError):
                store.get(a["id"])
            self.assertEqual(store.get(presets.BUILTIN_ID)["name"], "Story start kit")

    def test_capture_round_trip(self):
        s = session()
        s.apply_preset(presets.story_start_kit())
        captured = presets.capture(s.doc, "My loadout")
        self.assertIn("weaponspec_pistol_service_default", captured["characters"]["lucia"]["guns"])
        self.assertEqual(captured["characters"]["lucia"]["cash"], editors.CASH_LIMIT)
        fresh = session()
        fresh.apply_preset(captured)
        self.assertEqual(fresh.summary()["balances"]["Lucia"]["cash"], editors.CASH_LIMIT)
        self.assertEqual(fresh.summary()["balances"]["Lucia"]["checking"]["spendable"], 100_000)


def manifest(name: str, display: str, blobs=("0", "1")) -> bytes:
    out = b""
    for text in (name, display) + tuple(blobs):
        raw = text.encode()
        out += struct.pack("<I", len(raw)) + raw
    return out


def slot_files(data: bytes, slot: str = "SARC0003", display: str = "Chapter 3") -> dict:
    return {"0": data, "1": container.xbox_header_blob(data), "manifest": manifest(slot, display)}


BASE = "7952987A/saves/0009000000000001/00000000-0000-0000-0000-00007952987a"


def victory_zip() -> bytes:
    data = asav()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        for version, files in ((1, {"0": b"old", "manifest": manifest("SARC0003", "Old")}), (2, slot_files(data))):
            for blob, raw in files.items():
                z.writestr(f"saves/{BASE[9:]}/SARC0003~{emulator.fnv1a64('SARC0003')}/v{version}/{blob}", raw)
        for blob, raw in slot_files(data, "SARC0001", "Other").items():
            z.writestr(f"saves/{BASE[9:]}/SARC0001~{emulator.fnv1a64('SARC0001')}/v4/{blob}", raw)
        z.writestr(f"saves/{BASE[9:]}/Player~{emulator.fnv1a64('Player')}/v1/0", b"profile")
        z.writestr("storage/state.bin", b"storage")
    return buffer.getvalue()


class EmulatorTests(unittest.TestCase):
    def test_fnv1a64_vectors(self):
        self.assertEqual(emulator.fnv1a64(""), "cbf29ce484222325")
        self.assertEqual(emulator.fnv1a64("a"), "af63dc4c8601ec8c")

    def test_manifest(self):
        self.assertEqual(emulator.parse_manifest(manifest("SARC0003", "Chapter 3")), ["SARC0003", "Chapter 3", "0", "1"])
        self.assertIsNone(emulator.parse_manifest(b"\xff\xff\xff\x7fabc"))

    def test_scan_folder_picks_live_version(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "victory" / "data"
            folder = root / BASE / f"SARC0003~{emulator.fnv1a64('SARC0003')}"
            data = asav()
            for version, files in ((3, slot_files(data)), (5, {"0": data, "manifest": b"\x01"})):
                (folder / f"v{version}").mkdir(parents=True)
                for blob, raw in files.items():
                    (folder / f"v{version}" / blob).write_bytes(raw)
            scan = emulator.scan_folder(root)
            self.assertEqual(scan.platform, "VIctory")
            self.assertEqual(len(scan.saves), 1)
            save = scan.saves[0]
            self.assertEqual((save.slot, save.version, save.display), ("SARC0003", 3, "Chapter 3"))
            self.assertTrue(save.manifest_ok and save.hash_ok)
            self.assertEqual(save.info["slot"], "SARC0003")
            s = SaveSession(save.data, "port", test_keys(), "port")
            s.edit_cash(0, 7000)
            out = zipfile.ZipFile(io.BytesIO(emulator.slot_zip(save, s.export_files(container.XBOX))))
            names = sorted(out.namelist())
            self.assertEqual(names, [f"SARC0003~{emulator.fnv1a64('SARC0003')}/v4/{b}" for b in ("0", "1", "manifest")])
            jsav, _ = container.decode(out.read(names[0]), test_keys())
            self.assertIn(b"7000", jsav)

    def test_victory_export_zip_round_trip(self):
        raw = victory_zip()
        scan = emulator.scan_bytes(raw, "export.zip")
        self.assertTrue(scan.victory_export)
        self.assertEqual(scan.platform, "VIctory")
        self.assertEqual([s.slot for s in scan.saves], ["SARC0001", "SARC0003"])
        save = scan.saves[1]
        self.assertEqual(save.version, 2)
        s = SaveSession(save.data, "port", test_keys(), "port")
        s.edit_cash(0, 4321)
        rebuilt_raw = emulator.import_zip(scan, save, s.export_files(container.XBOX))
        rebuilt = zipfile.ZipFile(io.BytesIO(rebuilt_raw))
        names = rebuilt.namelist()
        slot_dir = f"saves/{BASE[9:]}/SARC0003~{emulator.fnv1a64('SARC0003')}/"
        self.assertEqual(sorted(n for n in names if n.startswith(slot_dir)),
                         [slot_dir + "v3/" + b for b in ("0", "1", "manifest")])
        self.assertIn("storage/state.bin", names)
        self.assertTrue(any("SARC0001" in n for n in names))
        self.assertTrue(any("Player~" in n for n in names))
        again = emulator.scan_bytes(rebuilt_raw, "x.zip")
        edited = next(x for x in again.saves if x.slot == "SARC0003")
        jsav, _ = container.decode(edited.data, test_keys())
        self.assertIn(b"4321", jsav)
        self.assertEqual(edited.header, container.xbox_header_blob(edited.data))

    def test_single_file_and_rejects(self):
        scan = emulator.scan_bytes(asav(), "0")
        self.assertEqual(scan.saves[0].slot, "SARC0003")
        with self.assertRaises(container.SaveFormatError):
            emulator.scan_bytes(b"nope", "x")
        with self.assertRaises(container.SaveFormatError):
            emulator.import_zip(scan, scan.saves[0], {"Save Game Data": b""})


class UpdateTests(unittest.TestCase):
    def reply(self, **kw):
        body = {"tag_name": "v9.9.0", "html_url": "https://github.com/sodaro-coder/Sodaros-Save-Editor-GTA6-Xbox/releases/tag/v9.9.0",
                "name": "9.9.0", "body": "notes", "draft": False, "prerelease": False}
        body.update(kw)
        return lambda url: json.dumps(body).encode()

    def test_newer_and_same(self):
        r = update.check(self.reply(), current="1.9.0")
        self.assertTrue(r["newer"])
        self.assertEqual(r["url"], "https://github.com/sodaro-coder/Sodaros-Save-Editor-GTA6-Xbox/releases/tag/v9.9.0")
        r = update.check(self.reply(tag_name="v1.9.0"), current="1.9.0")
        self.assertFalse(r["newer"])
        r = update.check(self.reply(tag_name="v1.8.0"), current="1.9.0")
        self.assertFalse(r["newer"])

    def test_untrusted_link_and_prerelease(self):
        r = update.check(self.reply(html_url="https://evil.example/x"), current="1.0.0")
        self.assertEqual(r["url"], update.RELEASES_PAGE)
        r = update.check(self.reply(prerelease=True), current="1.0.0")
        self.assertFalse(r["newer"])

    def test_no_releases_and_bad_reply(self):
        r = update.check(lambda url: b'{"_none": true}', current="1.9.0")
        self.assertIsNone(r["latest"])
        with self.assertRaises(update.UpdateError):
            update.check(lambda url: b"<html>", current="1.9.0")

    def test_only_asks_github_api(self):
        seen = []
        update.check(lambda url: seen.append(url) or b'{"_none": true}')
        self.assertEqual(seen, ["https://api.github.com/repos/sodaro-coder/Sodaros-Save-Editor-GTA6-Xbox/releases/latest"])

    def test_off_by_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings = update.UpdateSettings(Path(tmp))
            self.assertFalse(settings.enabled())
            settings.set_enabled(True)
            self.assertTrue(update.UpdateSettings(Path(tmp)).enabled())


if __name__ == "__main__":
    unittest.main()
