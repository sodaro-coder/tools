import json
import unittest

from synthetic_save import OUTFIT_SLOTS, jsav, wardrobe_ids

from xboxlab.save import arsenal, wardrobe
from xboxlab.save.jsav import EditError, JsavDocument


def doc():
    return JsavDocument.parse(jsav())


def roundtrip(d):
    again = JsavDocument.parse(d.to_bytes())
    for s in again.sections:
        json.loads(s.text)
    return again


def hx(v):
    return f"{v:08x}"


LUCIA, JASON = wardrobe_ids()


class ViewTests(unittest.TestCase):
    def test_reads_both_wardrobes(self):
        v = wardrobe.view(doc())
        lucia, jason = v["characters"]
        self.assertEqual(lucia["owned"].get("clothing"), 2)
        self.assertEqual([t["id"] for t in lucia["tattoos"]], [hx(LUCIA["tattoo"])])
        self.assertTrue(lucia["tattoos"][0]["worn"])
        self.assertEqual(lucia["hair"]["style"]["id"], hx(LUCIA["style"]))
        self.assertEqual(jason["hair"]["beard"]["id"], hx(JASON["beardKit"]))
        self.assertEqual(len(lucia["outfits"]), 11)
        self.assertEqual(lucia["outfits"][0]["state"], "used")
        self.assertEqual(lucia["outfits"][1]["state"], "leftover")
        self.assertTrue(lucia["outfits"][5]["hidden"])
        self.assertGreater(lucia["offered"]["clothing"], 1000)
        self.assertTrue(v["presets"])

    def test_catalogue_search_marks_owned(self):
        c = wardrobe.catalogue(doc(), "lucia", "clothing", "")
        owned = {x["id"] for x in c["items"] if x["owned"]}
        self.assertLessEqual(owned, {hx(g) for g in LUCIA["garments"]})
        t = wardrobe.catalogue(doc(), "jason", "tattoo", "")
        self.assertTrue(any(x["owned"] for x in t["items"]))


class ItemTests(unittest.TestCase):
    def test_add_garment_and_cosmetic(self):
        d = doc()
        lucia_makeup = next(i for i, it in wardrobe.data()["byId"].items()
                            if "L" in it["who"] and it["kind"] == "makeup")
        r = wardrobe.add_items(d, "lucia", [hx(LUCIA["garments"][2]), hx(lucia_makeup)], experimental=True)
        self.assertEqual(len(r["added"]), 2)
        c = wardrobe.Closet(roundtrip(d), 0)
        self.assertIn(LUCIA["garments"][2], c.owned)
        row = next(x for x in c.rows if x["item"] == LUCIA["garments"][2])
        self.assertEqual(row["list"], 4)
        self.assertEqual(row["parent_guid"], c.wardrobe)
        mk = next(x for x in c.rows if x["item"] == lucia_makeup)
        self.assertEqual(mk["list"], 1)
        # adding again changes nothing
        before = d.to_bytes()
        self.assertEqual(wardrobe.add_items(d, "lucia", [hx(LUCIA["garments"][2])])["added"], [])
        self.assertEqual(d.to_bytes(), before)

    def test_owned_hidden_garment_is_shown(self):
        d = doc()
        wardrobe.add_items(d, "lucia", [hx(LUCIA["garments"][3])])
        e = arsenal._unlock_entries(d)[LUCIA["garments"][0]]
        self.assertEqual(e[2], wardrobe.UNLOCKED)

    def test_other_characters_item_refused(self):
        d = doc()
        before = d.to_bytes()
        with self.assertRaises(EditError) as cm:
            wardrobe.add_items(d, "lucia", [hx(JASON["garments"][2])])
        self.assertEqual(cm.exception.code, "not_offered")
        self.assertEqual(d.to_bytes(), before)

    def test_untested_items_need_experimental(self):
        d = doc()
        edited = next(i for i, it in wardrobe.data()["byId"].items()
                      if it["who"] == "L" and it["kind"] == "clothing" and "g" not in it["tags"])
        r = wardrobe.add_items(d, "lucia", [hx(edited)])
        self.assertEqual(r["added"], [])
        self.assertTrue(r["skipped"])
        r = wardrobe.add_items(d, "lucia", [hx(edited)], experimental=True)
        self.assertEqual(len(r["added"]), 1)

    def test_barber_items_go_through_the_barber(self):
        d = doc()
        other = next(i for i, it in wardrobe.data()["byId"].items()
                     if "L" in it["who"] and it["slot"] == wardrobe.BARBER_SLOT["style"])
        r = wardrobe.add_items(d, "lucia", [hx(other)], experimental=True)
        self.assertEqual(r["added"], [])
        self.assertIn("Barber", r["skipped"][0])

    def test_unlock_all_respects_limit(self):
        d = doc()
        r = wardrobe.unlock_all(d, "jason")
        self.assertGreater(r["added"], 700)
        self.assertEqual(r["leftOut"], 0)
        c = wardrobe.Closet(roundtrip(d), 1)
        self.assertLessEqual(c.count, wardrobe.ITEM_LIMIT)
        # past the limit the rest is left out, not refused
        old = wardrobe.ITEM_LIMIT
        try:
            wardrobe.ITEM_LIMIT = c.count + 5
            r = wardrobe.unlock_all(d, "jason", experimental=False, kinds=["clothing", "makeup", "piercing"])
        finally:
            wardrobe.ITEM_LIMIT = old
        self.assertLessEqual(r["added"], 5)

    def test_remove_keeps_worn_and_tattoos(self):
        d = doc()
        r = wardrobe.remove_items(d, "lucia", [hx(LUCIA["garments"][0]), hx(LUCIA["garments"][1]), hx(LUCIA["tattoo"])])
        self.assertEqual(len(r["removed"]), 1)
        self.assertEqual(len(r["kept"]), 2)
        c = wardrobe.Closet(roundtrip(d), 0)
        self.assertNotIn(LUCIA["garments"][0], c.owned)
        self.assertIn(LUCIA["garments"][1], c.owned)


class BarberTests(unittest.TestCase):
    def test_hairstyle_swaps_row_and_looks(self):
        d = doc()
        new = int(wardrobe.data()["barber"]["styles"]["lucia"][2][0], 16)
        r = wardrobe.barber(d, "lucia", "style", hx(new))
        self.assertEqual(r["looks"], 2)
        d = roundtrip(d)
        c = wardrobe.Closet(d, 0)
        self.assertEqual([x["item"] for x in c.barber["style"]], [new])
        looks = wardrobe.Looks(d)
        for rec in wardrobe._hair_of(looks, 0):
            self.assertIn(new, [n for n, _ in rec["kits"]])
            self.assertNotIn(LUCIA["style"], [n for n, _ in rec["kits"]])
        # Jason is untouched
        self.assertEqual(wardrobe.Closet(d, 1).barber["style"][0]["item"], JASON["style"])

    def test_beard_and_colour(self):
        d = doc()
        b = wardrobe.data()["barber"]
        beard = sorted(b["beardWorn"])[1]
        colour = sorted(b["beardColourWorn"])[1]
        wardrobe.barber(d, "jason", "beard", beard)
        wardrobe.barber(d, "jason", "beardColour", colour)
        d = roundtrip(d)
        base = wardrobe.Looks(d).record(1, wardrobe.BASE_LOOK)
        kits = [n for n, _ in base["kits"]]
        self.assertIn(int(b["beardWorn"][beard], 16), kits)
        self.assertNotIn(JASON["beardKit"], kits)
        want = [int(b["beardColourWorn"][colour][0], 16)] + [int(x, 16) for x in b["beardColourWorn"][colour][1]]
        for k in want:
            self.assertIn(k, kits)
        for k in JASON["beardColourKits"]:
            self.assertNotIn(k, kits)
        self.assertEqual(wardrobe.Closet(d, 1).barber["beardColour"][0]["item"], int(colour, 16))

    def test_story_style_takes_the_row_out(self):
        d = doc()
        story = wardrobe.data()["storyHair"]["lucia"][0][0]
        r = wardrobe.barber(d, "lucia", "story", story)
        self.assertTrue(r["notes"])
        d = roundtrip(d)
        self.assertEqual(wardrobe.Closet(d, 0).barber["style"], [])
        base = wardrobe.Looks(d).record(0, wardrobe.BASE_LOOK)
        self.assertIn(int(story, 16), [n for n, _ in base["kits"]])

    def test_wrong_character_refused(self):
        with self.assertRaises(EditError):
            wardrobe.barber(doc(), "lucia", "beard", sorted(wardrobe.data()["barber"]["beardWorn"])[0])

    def test_repair_several_rows(self):
        d = doc()
        c = wardrobe.Closet(d, 0)
        w = arsenal._Writer(c.view)
        w.add_row(1, c.wardrobe, LUCIA["style"], wardrobe.BARBER_SLOT["style"], 1, False)
        w.verify(c.view)
        with self.assertRaises(EditError) as cm:
            wardrobe.barber(d, "lucia", "style", wardrobe.data()["barber"]["styles"]["lucia"][2][0])
        self.assertEqual(cm.exception.code, "several_rows")
        r = wardrobe.repair_looks(d, "lucia")
        self.assertIn("extra", r["fixed"][0])
        self.assertEqual(len(wardrobe.Closet(d, 0).barber["style"]), 1)


class TattooTests(unittest.TestCase):
    def test_add_moves_the_worn_flag(self):
        d = doc()
        new = LUCIA["tattoos"][0]
        wardrobe.tattoos(d, "lucia", add=[hx(new)])
        d = roundtrip(d)
        c = wardrobe.Closet(d, 0)
        self.assertEqual([r["item"] for r in c.tattoos], [LUCIA["tattoo"], new])
        self.assertEqual([c.flag[r["guid"]] for r in c.tattoos], [False, True])
        looks = wardrobe.Looks(d)
        for key in (wardrobe.BASE_LOOK, 0x13CBED55):
            self.assertEqual(looks.record(0, key)["kits"][-1][0], new)
        self.assertNotIn(new, [n for n, _ in looks.record(0, 0x2750D0B2)["kits"]])

    def test_remove_takes_row_and_kit(self):
        d = doc()
        wardrobe.tattoos(d, "lucia", add=[hx(LUCIA["tattoos"][0])])
        wardrobe.tattoos(d, "lucia", remove=[hx(LUCIA["tattoos"][0])])
        d = roundtrip(d)
        c = wardrobe.Closet(d, 0)
        self.assertEqual([r["item"] for r in c.tattoos], [LUCIA["tattoo"]])
        self.assertTrue(c.flag[c.tattoos[0]["guid"]])
        base = wardrobe.Looks(d).record(0, wardrobe.BASE_LOOK)
        self.assertNotIn(LUCIA["tattoos"][0], [n for n, _ in base["kits"]])
        self.assertIn(LUCIA["tattoo"], [n for n, _ in base["kits"]])

    def test_other_characters_tattoo_refused(self):
        with self.assertRaises(EditError):
            wardrobe.tattoos(doc(), "jason", add=[hx(LUCIA["tattoos"][0])])


class OutfitTests(unittest.TestCase):
    def test_preset_goes_into_first_free_slot(self):
        d = doc()
        p = next(p for p in wardrobe.view(d)["presets"] if p["who"] == "L")
        r = wardrobe.outfits(d, "lucia", "preset", {"preset": p["i"]})
        # slot 1 is in use; the leftover name in slot 2 counts as free
        self.assertEqual(r["slot"], hx(OUTFIT_SLOTS[1]))
        d = roundtrip(d)
        rec = wardrobe.Looks(d).record(0, OUTFIT_SLOTS[1])
        preset = wardrobe.data()["presets"][p["i"]]
        self.assertEqual(rec["kits"], [(int(n, 16), int(s, 16)) for n, s in preset["kits"]])
        self.assertEqual(rec["label"], int(preset["label"], 16))

    def test_editor_saves_owned_garments_and_adds_missing(self):
        d = doc()
        kits = [{"id": hx(LUCIA["garments"][1])}, {"id": hx(LUCIA["garments"][2])}]
        r = wardrobe.outfits(d, "lucia", "save", {"kits": kits, "slot": hx(OUTFIT_SLOTS[3])})
        self.assertEqual(r["addedPieces"], 1)
        d = roundtrip(d)
        rec = wardrobe.Looks(d).record(0, OUTFIT_SLOTS[3])
        self.assertEqual([n for n, _ in rec["kits"]], [LUCIA["garments"][1], LUCIA["garments"][2]])
        self.assertEqual(rec["label"], wardrobe.OUTFIT_LABEL)
        self.assertIn(LUCIA["garments"][2], wardrobe.Closet(d, 0).owned)

    def test_hidden_slot_and_unknown_piece_refused(self):
        d = doc()
        before = d.to_bytes()
        with self.assertRaises(EditError):
            wardrobe.outfits(d, "lucia", "save", {"kits": [{"id": hx(LUCIA["garments"][1])}], "slot": hx(0xA1205245)})
        with self.assertRaises(EditError):
            wardrobe.outfits(d, "lucia", "save", {"kits": [{"id": hx(JASON["garments"][1])}]})
        self.assertEqual(d.to_bytes(), before)

    def test_clear_and_share_round_trip(self):
        d = doc()
        code = wardrobe.outfits(d, "lucia", "share", {"slot": hx(OUTFIT_SLOTS[0])})["code"]
        self.assertTrue(code.startswith(wardrobe.SHARE_PREFIX))
        wardrobe.outfits(d, "lucia", "clear", {"slot": hx(OUTFIT_SLOTS[0])})
        rec = wardrobe.Looks(d).record(0, OUTFIT_SLOTS[0])
        self.assertEqual((rec["kits"], rec["label"]), ([], 0))
        r = wardrobe.outfits(d, "lucia", "import", {"code": code})
        self.assertEqual(r["slot"], hx(OUTFIT_SLOTS[0]))
        with self.assertRaises(EditError):
            wardrobe.outfits(d, "jason", "import", {"code": code})
        with self.assertRaises(EditError):
            wardrobe.decode_share(code[:-2] + "00")

    def test_ten_outfit_limit(self):
        d = doc()
        g = LUCIA["garments"][1]
        for i in range(9):
            wardrobe.outfits(d, "lucia", "save", {"kits": [{"id": hx(g)}]})
        with self.assertRaises(EditError) as cm:
            wardrobe.outfits(d, "lucia", "save", {"kits": [{"id": hx(g)}]})
        self.assertEqual(cm.exception.code, "slot_in_use")
        self.assertNotIn(g, [n for n, _ in wardrobe.Looks(d).record(0, 0xA1205245)["kits"]])


if __name__ == "__main__":
    unittest.main()
