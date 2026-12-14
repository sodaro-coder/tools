import hashlib
import os
import struct
import unittest

from synthetic_save import asav, jsav, test_keys

from xboxlab.save import container
from xboxlab.save.container import SaveFormatError
from xboxlab.save.crypto import aes_ctr
from xboxlab.save.editors import Inventory, Stats
from xboxlab.save.jsav import EditError, JsavDocument, locate
from xboxlab.save.names import joaat, label, name
from xboxlab.save.session import SaveSession


class Lz4Tests(unittest.TestCase):
    def test_roundtrip_varied_inputs(self):
        samples = [b"", b"a", b"abc" * 1000, os.urandom(5000), (b'{"$0x12345678":[1,2,3],' * 4000) + b"}",
                   bytes(70000), b"xy" * 40000 + os.urandom(300)]
        for sample in samples:
            packed = container.lz4_compress(sample)
            self.assertEqual(container.lz4_decompress(packed, len(sample)), sample)

    def test_json_like_data_compresses(self):
        sample = (b'{"$0xb4bfeab1":[1,2,3,4],"$0xc5730137":[0,0,1,2]},' * 5000)
        self.assertLess(len(container.lz4_compress(sample)), len(sample) // 10)

    def test_rejects_bad_offset(self):
        with self.assertRaises(SaveFormatError):
            container.lz4_decompress(bytes([0x10, 0x41, 0x05, 0x00]), 100)

    def test_rejects_output_bomb(self):
        packed = container.lz4_compress(bytes(10000))
        with self.assertRaises(SaveFormatError):
            container.lz4_decompress(packed, 100)


class CryptoTests(unittest.TestCase):
    def test_ctr_matches_reference_and_is_symmetric(self):
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        key, counter = bytes(range(32)), bytes([0xFF] * 15 + [0xFE])  # exercises counter wrap-around
        data = os.urandom(1000)
        reference = Cipher(algorithms.AES(key), modes.CTR(counter)).encryptor().update(data)
        self.assertEqual(aes_ctr(key, counter, data), reference)
        self.assertEqual(aes_ctr(key, counter, reference), data)

    def test_windows_counter_construction_matches_ctr(self):
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
        from xboxlab.save import crypto
        key, counter = os.urandom(32), bytes([0xFF] * 16)
        data = os.urandom(77)
        blocks = crypto._counter_blocks(counter, 5)
        ecb = Cipher(algorithms.AES(key), modes.ECB()).encryptor().update(blocks)
        expected = Cipher(algorithms.AES(key), modes.CTR(counter)).encryptor().update(data)
        self.assertEqual(crypto._xor(data, ecb), expected)

    def test_trailer_equals_hmac_construction(self):
        import hmac
        secret = os.urandom(32)
        inner_state = _state_after(bytes(b ^ 0x36 for b in secret.ljust(64, b"\0")))
        outer_state = _state_after(bytes(b ^ 0x5C for b in secret.ljust(64, b"\0")))
        keys = container.SaveKeys(bytes(32), bytes(16), inner_state, outer_state)
        message = os.urandom(3000)
        self.assertEqual(container.integrity_trailer(keys, message), hmac.new(secret, message, hashlib.sha256).digest())


def _state_after(block: bytes) -> tuple:
    return container._compress((0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A, 0x510E527F, 0x9B05688C, 0x1F83D9AB,
                                0x5BE0CD19), block)


class ContainerTests(unittest.TestCase):
    def test_decode_synthetic_container(self):
        data, header = container.decode(asav(), test_keys())
        self.assertEqual(data, jsav())
        self.assertEqual(header.platform, "Xbox Series X|S")
        self.assertEqual(header.slot, "SARC0003")
        self.assertEqual(header.title, "(Autosave) Test Run")
        self.assertAlmostEqual(header.completion, 42.5)

    def test_tampering_is_detected(self):
        raw = bytearray(asav())
        raw[0x200] ^= 1
        with self.assertRaises(SaveFormatError) as caught:
            container.decode(bytes(raw), test_keys())
        self.assertEqual(caught.exception.code, "bad_trailer")
        raw = bytearray(asav())
        raw[0x30] ^= 1
        with self.assertRaises(SaveFormatError) as caught:
            container.decode(bytes(raw), test_keys())
        self.assertEqual(caught.exception.code, "bad_checksum")

    def test_encode_roundtrip_and_platform_convert(self):
        raw = asav()
        rebuilt = container.encode(jsav(), raw, test_keys())
        self.assertEqual(container.decode(rebuilt, test_keys())[0], jsav())
        ps5 = container.convert(raw, test_keys(), container.PS5)
        self.assertEqual(container.parse_header(ps5).version, container.PS5)
        self.assertEqual(ps5[container.HEADER_SIZE:-32], raw[container.HEADER_SIZE:-32])

    def test_xbox_header_blob(self):
        blob = container.xbox_header_blob(asav())
        self.assertEqual(len(blob), 0x128)
        version, size = struct.unpack_from("<II", blob, 0)
        self.assertEqual((version, size), (6, len(asav())))
        self.assertEqual(container._header_blob_chain(blob), struct.unpack_from("<I", blob, 0x0C)[0])

    def test_keys_file_parsing(self):
        keys = test_keys()
        script = ('SAVE_KEY = bytes.fromhex("%s")\nINITIAL_COUNTER = bytes.fromhex("%s")\n'
                  'INNER_STATE = (%s)\nOUTER_STATE = (%s)\n') % (
            keys.key.hex(), keys.counter.hex(), ", ".join(hex(w) for w in keys.inner),
            ", ".join(hex(w) for w in keys.outer))
        self.assertEqual(container.parse_keys(script, verify=False), keys)
        self.assertEqual(container.parse_keys(keys.to_json(), verify=False), keys)
        with self.assertRaises(SaveFormatError) as caught:
            container.parse_keys(script)
        self.assertEqual(caught.exception.code, "keys_wrong")

    def test_describe_without_keys(self):
        info = container.describe(asav())
        self.assertEqual(info["slot"], "SARC0003")
        self.assertTrue(info["headerOk"])
        with self.assertRaises(SaveFormatError):
            container.describe(b"PK\x03\x04 not a save")


class JsavTests(unittest.TestCase):
    def test_parse_and_rebuild_is_identical(self):
        self.assertEqual(JsavDocument.parse(jsav()).to_bytes(), jsav())

    def test_locate_nested(self):
        text = '{"a":{"b":[10,{"c":true},30]},"d":"x"}'
        start, end = locate(text, ["a", "b", 1, "c"])
        self.assertEqual(text[start:end], "true")
        with self.assertRaises(EditError):
            locate(text, ["a", "b", 7])

    def test_in_place_edit_preserves_everything_else(self):
        doc = JsavDocument.parse(jsav())
        idx = doc.index_of(0x12345678)
        doc.set_value(idx, ["$0x12345678", "$0x0bad0bad", 1], 99, expect=2)
        out = doc.to_bytes()
        again = JsavDocument.parse(out)
        self.assertEqual(again.read(idx, ["$0x12345678", "$0x0bad0bad"]), [1, 99, 3])
        self.assertEqual(again.sections[0].text, JsavDocument.parse(jsav()).sections[0].text)
        self.assertEqual(len(out) % 16, 0)

    def test_stale_and_type_guards(self):
        doc = JsavDocument.parse(jsav())
        idx = doc.index_of(0x12345678)
        with self.assertRaises(EditError):
            doc.set_value(idx, ["$0x12345678", "$0x0bad0bad", 1], 5, expect=7)
        with self.assertRaises(EditError):
            doc.set_value(idx, ["$0x12345678", "$0x9abcdef0"], 3)
        doc.set_value(idx, ["$0x12345678", "$0x9abcdef0"], False)


class EditorTests(unittest.TestCase):
    def test_names(self):
        self.assertEqual(joaat("currency_cash"), 0x7C407083)
        self.assertEqual(name(0x7C407083, "items"), "currency_cash")
        self.assertEqual(label(0x7C407083, "items"), "Cash")

    def test_stats_rows_and_float_format(self):
        doc = JsavDocument.parse(jsav())
        stats = Stats(doc)
        rows = stats.rows()
        accuracy = next(r for r in rows if r.base == "accuracy")
        self.assertAlmostEqual(accuracy.value, 32.670002)
        stats.set(accuracy.group, accuracy.row, 99.5)
        self.assertIn(b"99.500000", doc.sections[doc.index_of(0x0635CBD9)].text)
        pocket = next(r for r in rows if r.base == "moneyownednowpocket")
        with self.assertRaises(EditError):
            stats.set(pocket.group, pocket.row, 5)

    def test_inventory_and_cash_mirroring(self):
        session = SaveSession(asav(), "test", test_keys())
        summary = session.summary()
        self.assertEqual(summary["balances"]["Lucia"]["cash"], 1500)
        session.edit_cash(0, 20000)
        stats = {(r["name"], r["ownerIndex"]): r["value"] for r in session.stats()}
        self.assertEqual(stats[("moneyownednowpocket", 1)], 20000)
        self.assertEqual(stats[("moneyownednow", 1)], 6500 + 18500)
        self.assertEqual(stats[("moneyownednowpocket", 2)], 300)
        with self.assertRaises(EditError):
            session.edit_cash(0, 20001)

    def test_bank_savings_and_stash(self):
        session = SaveSession(asav(), "test", test_keys())
        lucia = session.summary()["balances"]["Lucia"]
        self.assertEqual((lucia["checking"]["value"], lucia["checking"]["max"], lucia["checking"]["tier"]),
                         (5000, 100000, "Silver"))
        session.edit_account(0, "checking", 60000)
        lucia = session.summary()["balances"]["Lucia"]
        self.assertEqual(lucia["checking"]["value"], 60000)
        rows = {r["item"]: r for r in session.inventory()}
        self.assertTrue(any(r["quantity"] == 15000 for r in session.inventory()))
        self.assertTrue(any(r["quantity"] == 45000 for r in session.inventory()))
        stats = {(r["name"], r["ownerIndex"]): r["value"] for r in session.stats()}
        self.assertEqual(stats[("moneyownednowbank", 1)], 60000)
        self.assertEqual(stats[("moneyownednow", 1)], 6500 + 55000)
        ledger = session.doc.sections[session.doc.index_of(0x6296C122)].json()
        newest = ledger["$0x24d043f2"]["$0x6296c122"]["$0x45a134ec"]["$0x1e1e8a08"][1]
        self.assertEqual((newest["$0x818f6f6d"], newest["$0xa662d8be"]), (60000, 57000))
        with self.assertRaises(EditError):
            session.edit_account(0, "checking", 100001)
        session.edit_account(0, "savings", 4000)
        stats = {(r["name"], r["ownerIndex"]): r["value"] for r in session.stats()}
        self.assertEqual(stats[("moneyownednowsavings", 1)], 4000)
        with self.assertRaises(EditError):
            session.edit_account(0, "savings", 5001)
        session.edit_account(0, "stash", 20000)
        self.assertEqual(session.summary()["balances"]["Lucia"]["stash"]["value"], 20000)
        with self.assertRaises(EditError):
            session.edit_account(1, "checking", 10)  # Jason has no bank boxes in this save
        reopened = SaveSession(session.export_files()["Save Game Data"], "x", test_keys())
        self.assertEqual(reopened.summary()["balances"]["Lucia"]["checking"]["value"], 60000)
        del rows

    def test_arsenal_adds_guns_and_ammo(self):
        from xboxlab.save import arsenal
        session = SaveSession(asav(), "test", test_keys())
        offers = session.arsenal()
        lucia = offers["characters"][0]
        knife = next(g for g in lucia["guns"] if g["spec"] == "weaponspec_melee_knife_default")
        self.assertTrue(knife["owned"])
        pistol = "weaponspec_pistol_service_default"
        result = session.add_guns(0, [pistol, "weaponspec_thrown_grenade_default", "weaponspec_melee_knife_default"])
        self.assertEqual(len(result["added"]), 2)  # the knife is already owned
        view = arsenal.InventoryView(session.doc, 0)
        self.assertIn(arsenal.names.joaat(pistol), view.weapons)
        self.assertIn(arsenal.names.joaat(pistol), view.history)
        self.assertEqual(view.history, sorted(view.history))
        kit_parts = [r for r in view.rows if r["list"] == 1 and r["item"] in
                     {arsenal.names.joaat(p) for p, _ in arsenal.catalog()["guns"][pistol]["parts"]}]
        self.assertEqual(len(kit_parts), len(arsenal.catalog()["guns"][pistol]["parts"]))
        self.assertIn(arsenal.names.joaat("ammo_thrown_grenade"), view.ammo)
        session.add_ammo(1, ["smg", "pistol", "launched_rpg"])  # Jason already has pistol ammo
        jason = arsenal.InventoryView(session.doc, 1)
        self.assertIn(arsenal.names.joaat("ammo_smg"), jason.ammo)
        with self.assertRaises(EditError):
            session.add_guns(1, ["weaponspec_thrown_grenade_default"])  # not verified for Jason
        reopened = SaveSession(session.export_files()["Save Game Data"], "x", test_keys())
        self.assertIn(arsenal.names.joaat(pistol), arsenal.InventoryView(reopened.doc, 0).weapons)
        self.assertTrue(session.undo() and session.undo())
        self.assertNotIn(arsenal.names.joaat(pistol), arsenal.InventoryView(session.doc, 0).weapons)

    def test_legendary_weapons(self):
        from xboxlab.save import arsenal
        session = SaveSession(asav(), "test", test_keys())
        legend = arsenal.catalog()["legendary"]
        # one finish whose base gun has a verified recipe for Lucia, two finishes of one gun, one for an owned gun
        verified = set(arsenal.catalog()["offered"]["lucia"])
        pick = next(e for e in legend if e["gun"] in verified)
        same_gun = [e for e in legend if e["gun"] == pick["gun"]]
        offers = {o["kit"]: o for o in session.arsenal()["characters"][0]["legendary"]}
        self.assertTrue(offers[pick["kit"]]["addable"])
        kits = [e["kit"] for e in same_gun]
        session_result = arsenal.add_legendary(session.doc, 0, kits)
        self.assertEqual(len(session_result), len(kits))
        view = arsenal.InventoryView(session.doc, 0)
        gun = int(pick["gunHash"], 16)
        weapon = next(r for r in view.rows if r["list"] == 3 and r["item"] == gun)
        kids = [r for r in view.rows if r["list"] == 1 and r["parent_guid"] == weapon["guid"]]
        flags = arsenal._values(view.inv[arsenal.LISTS[0]][arsenal.F])
        equipped = [k for k in kids if flags[k["pos"]]]
        self.assertEqual([k["item"] for k in equipped], [int(kits[-1], 16)])  # only the last finish is in use
        self.assertTrue(all(any(k["item"] == int(x, 16) for k in kids) for x in kits))
        self.assertEqual(arsenal.add_legendary(session.doc, 0, kits), [])  # already held: nothing added
        reopened = SaveSession(session.export_files()["Save Game Data"], "x", test_keys())
        self.assertIn(gun, arsenal.InventoryView(reopened.doc, 0).weapons)

    def test_every_legendary_for_both_characters(self):
        from xboxlab.save import arsenal
        session = SaveSession(asav(), "test", test_keys())
        for character in (0, 1):
            offers = session.arsenal()["characters"][character]["legendary"]
            addable = [o["kit"] for o in offers if o["addable"] and not o["held"]]
            self.assertGreater(len(addable), 40)
            added = session.add_legendary(character, addable)["added"]
            self.assertEqual(len(added), len(addable))
            again = session.arsenal()["characters"][character]["legendary"]
            self.assertTrue(all(o["held"] for o in again if o["kit"] in addable))
        reopened = SaveSession(session.export_files()["Save Game Data"], "x", test_keys())
        arsenal.InventoryView(reopened.doc, 0)
        arsenal.InventoryView(reopened.doc, 1)

    def test_every_gun_and_ammo_for_both_characters(self):
        session = SaveSession(asav(), "test", test_keys())
        for character in (0, 1):
            c = session.arsenal()["characters"][character]
            session.add_guns(character, [g["spec"] for g in c["guns"] if not g["owned"]])
            session.add_ammo(character, [a["type"] for a in c["ammo"] if not a["owned"]])
            c = session.arsenal()["characters"][character]
            self.assertTrue(all(g["owned"] for g in c["guns"]))
            self.assertTrue(all(a["owned"] for a in c["ammo"]))

    def test_consumables_fill_and_set(self):
        session = SaveSession(asav(), "test", test_keys())
        session.set_consumables(0, {"adrenaline": "max", "cigarettes": 20})
        items = {i["key"]: i["count"] for i in session.arsenal()["consumables"][0]["items"]}
        self.assertEqual((items["adrenaline"], items["cigarettes"]), (3, 20))
        session.set_consumables(0, {"cigarettes": 40})
        items = {i["key"]: i["count"] for i in session.arsenal()["consumables"][0]["items"]}
        self.assertEqual(items["cigarettes"], 40)
        with self.assertRaises(EditError):
            session.set_consumables(0, {"cigarettes": 41})
        with self.assertRaises(EditError):
            session.set_consumables(0, {"cigarettes": 0})
        session.set_consumables(1, {c["key"]: "max" for c in session.arsenal()["consumables"][1]["items"] if not c["experimental"]})
        reopened = SaveSession(session.export_files()["Save Game Data"], "x", test_keys())
        jason = {i["key"]: i["count"] for i in reopened.arsenal()["consumables"][1]["items"]}
        self.assertEqual(jason["zombix"], 5)

    def test_story_cheats(self):
        session = SaveSession(asav(), "test", test_keys())
        view = session.cheats()
        present = [c for c in view["cheats"] if c["present"]]
        self.assertEqual(len(present), 5)
        self.assertFalse(any(c["unlocked"] for c in present))
        done = session.unlock_cheats([c["unlock"] for c in view["cheats"]], True)["unlocked"]
        self.assertEqual(len(done), 6)  # five cheats in this save plus the before-the-ending switch
        view = session.cheats()
        self.assertTrue(all(c["unlocked"] for c in view["cheats"] if c["present"]))
        self.assertTrue(view["storyMarker"])
        self.assertEqual(session.unlock_cheats([present[0]["unlock"]], False)["unlocked"], [])

    def test_legendary_sets_unlock_state(self):
        from xboxlab.save import arsenal
        session = SaveSession(asav(), "test", test_keys())
        first = arsenal.catalog()["legendary"][0]
        offer = next(o for o in session.arsenal()["characters"][0]["legendary"] if o["kit"] == first["kit"])
        if not offer["addable"]:
            self.skipTest("first legendary needs its gun")
        session.add_legendary(0, [first["kit"]])
        state = arsenal._unlock_entries(session.doc)[int(first["kit"], 16)][2]
        self.assertEqual(state & 15, 15)

    def test_reveal_map(self):
        session = SaveSession(asav(), "test", test_keys())
        before = session.cheats()["map"]
        self.assertEqual((before["revealed"], before["total"], before["visited"]), (2, 889, 1))
        result = session.reveal_map()
        self.assertEqual((result["added"], result["visited"]), (887, 1))
        after = session.cheats()["map"]
        self.assertEqual((after["revealed"], after["visited"]), (889, 2))
        self.assertEqual(session.reveal_map(), {"added": 0, "visited": 0})
        reopened = SaveSession(session.export_files()["Save Game Data"], "x", test_keys())
        self.assertEqual(reopened.cheats()["map"]["revealed"], 889)

    def test_gym_memberships(self):
        session = SaveSession(asav(), "test", test_keys())
        gyms = session.cheats()["gyms"]
        self.assertTrue(gyms["available"])
        self.assertEqual(sum(g["owned"] for g in gyms["gyms"]), 1)
        added = session.add_gyms([g["id"] for g in gyms["gyms"]])["added"]
        self.assertEqual(len(added), 7)
        self.assertTrue(all(g["owned"] for g in session.cheats()["gyms"]["gyms"]))
        stat = next(r for r in session.stats() if r["name"] == "gymmembershipowned")
        self.assertEqual(stat["value"], 8)

    def test_every_extra_gun_and_finish(self):
        session = SaveSession(asav(), "test", test_keys())
        for character in (0, 1):
            c = session.arsenal()["characters"][character]
            session.add_guns(character, [g["spec"] for g in c["guns"] if not g["owned"] and not g["thrown"]])
            c = session.arsenal()["characters"][character]
            self.assertTrue(all(g["owned"] for g in c["guns"] if not g["thrown"]))
            self.assertGreater(len(c["finishes"]), 30)
            session.add_finishes(character, [f["kit"] for f in c["finishes"] if not f["held"]])
            c = session.arsenal()["characters"][character]
            self.assertTrue(all(f["held"] for f in c["finishes"]))
        reopened = SaveSession(session.export_files()["Save Game Data"], "x", test_keys())
        self.assertTrue(all(g["owned"] for g in reopened.arsenal()["characters"][1]["guns"] if not g["thrown"]))

    def test_arsenal_refuses_damaged_inventory(self):
        from xboxlab.save import arsenal
        session = SaveSession(asav(), "test", test_keys())
        idx = session.doc.index_of(0xD3F59A5E)
        session.doc.set_value(idx, [ "$0x7a47cb05", "$0xd3f59a5e", "$0x789bdd41", 0, "$0xabb1e011", "$data", 0], 99)
        with self.assertRaises(EditError):
            session.add_ammo(0, ["smg"])

    def test_ammo_edit_limits_and_undo(self):
        session = SaveSession(asav(), "test", test_keys())
        ammo = next(r for r in session.inventory() if r["category"] == "ammo" and r["characterIndex"] == 1)
        session.edit_quantity(1, ammo["row"], 9999, ammo["quantity"])
        with self.assertRaises(EditError):
            session.edit_quantity(1, ammo["row"], 10000, 9999)
        cash = next(r for r in session.inventory() if r["category"] == "money")
        with self.assertRaises(EditError):
            session.edit_quantity(cash["characterIndex"], cash["row"], 5, cash["quantity"])
        self.assertTrue(session.undo())
        again = next(r for r in session.inventory() if r["id"] == ammo["id"])
        self.assertEqual(again["quantity"], 120)

    def test_export_roundtrip_and_xbox_blobs(self):
        session = SaveSession(asav(), "test", test_keys())
        self.assertEqual(session.build_container(), asav())  # unchanged save comes back byte-identical
        session.edit_cash(1, 999)
        files = session.export_files()
        self.assertEqual(set(files), {"Save Game Data", "Save Game Header"})
        reopened = SaveSession(files["Save Game Data"], "edited", test_keys())
        self.assertEqual(reopened.summary()["balances"]["Jason"]["cash"], 999)
        self.assertEqual(container.xbox_header_blob(files["Save Game Data"]), files["Save Game Header"])

    def test_encrypted_save_needs_keys(self):
        with self.assertRaises(SaveFormatError) as caught:
            SaveSession(asav(), "test", None)
        self.assertEqual(caught.exception.code, "keys_missing")

    def test_search_and_browse(self):
        session = SaveSession(jsav(), "plain", None)
        self.assertTrue(session.search("currency"))
        tree = session.browse(0, [])
        self.assertEqual(tree["kind"], "object")


if __name__ == "__main__":
    unittest.main()
