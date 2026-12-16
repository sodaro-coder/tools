import json
import os
import tempfile
import unittest
from pathlib import Path

import playas_save as ps
from synthetic_save import asav, jsav, test_keys, wardrobe_ids

from xboxlab.save import playas, wardrobe
from xboxlab.save.jsav import EditError, JsavDocument
from xboxlab.save.session import SaveSession


def doc(**kw):
    return JsavDocument.parse(ps.jsav(**kw))


def kits(d, key):
    return [k for k, _ in playas._Entry(d).records[key]["kits"]]


class PlayAsTests(unittest.TestCase):
    def test_data_has_the_four_looks(self):
        looks = playas.data()["looks"]
        self.assertEqual(set(looks), {"mandy", "tal_sr", "valentina", "vicki"})
        for lk in looks.values():
            self.assertTrue(lk["face"] and lk["worn"] and lk["cache"])
            self.assertTrue(set(lk["zone"]) <= set(lk["cache"]))

    def test_view_before_and_after(self):
        d = doc()
        v = playas.view(d)
        self.assertTrue(v["available"], v)
        self.assertIsNone(v["wearing"])
        self.assertEqual(v["wearingName"], "Lucia")
        playas.wear(d, "vicki", experimental=True)
        v = playas.view(d)
        self.assertEqual((v["wearing"], v["wearingName"]), ("vicki", "Vicki"))

    def test_vicki_look_is_written_as_the_working_saves_have_it(self):
        d = doc()
        vicki = playas.data()["looks"]["vicki"]
        r = playas.wear(d, "vicki", experimental=True)
        self.assertIn("Vicki", r["done"][0])
        look = {k for k, _ in vicki["face"] + vicki["hair"] + vicki["body"]}
        for key in playas.FACE_RECORDS:
            have = kits(d, key)
            self.assertTrue(look <= set(have), hex(key))
            for own in ps.OWN_FACE:          # her own face, eyes, hands, brows, lashes, complexion are gone
                self.assertNotIn(own, have)
            for keep in ps.OWN_KEEP[:3]:     # skin overlay, teeth and eye caps stay
                self.assertIn(keep, have)
            self.assertNotIn(playas.UPPER_SKIN, have)   # her upper-body skin doesn't: Vicki brings her own
        worn = kits(d, playas.WORN)
        self.assertTrue({k for k, _ in vicki["worn"]} <= set(worn))
        self.assertNotIn(wardrobe_ids()[0]["garments"][1], worn)   # Lucia's own garment came off
        for keep in ps.OWN_KEEP[:3]:
            self.assertIn(keep, worn)
        e = playas._Entry(d)
        self.assertEqual((e.pointer(playas.K_ACTIVE), e.pointer(playas.K_LAST)), (playas.WORN, playas.WORN))
        cache = [playas._kit_of(x) for x in e.cache()]
        self.assertEqual(cache[:12], ps.OWN_FACE + ps.OWN_KEEP + [0x11111111, 0x22222222])  # the game's first 12 stay
        self.assertEqual(cache[22], 0x33333333)                                            # and entry 22 stays put
        zone = [k for k in vicki["zone"] if k in worn]
        self.assertEqual(cache[12:12 + min(10, len(zone))], zone[:10])
        self.assertIn(ps.USER_CACHE, cache)                                                # a hat she had stays cached
        for k in [k for k in vicki["zone"] + vicki["after"] if k in worn and k in vicki["cache"]]:
            self.assertIn(k, cache)
        again = JsavDocument.parse(d.to_bytes())          # the save still parses and reads the same
        self.assertEqual(playas.view(again)["wearing"], "vicki")

    def test_vicki_is_the_full_body_version(self):
        """Aj's report: Vicki came out as Lucia with a bigger chest. The working save carries Vicki's own build and
        two shape kits, and none of Lucia's build or slider kits; without them the game drew the body it had."""
        d = JsavDocument.parse(ps.jsav(extra=(ps.LUCIA_BUILD, ps.LUCIA_SLIDER)))
        playas.wear(d, "vicki", experimental=True)
        shape = playas.data()["shape"]
        for key in playas.FACE_RECORDS:
            have = kits(d, key)
            for k in playas.BODY_EXTRA["vicki"]:
                self.assertIn(k, have, hex(k))
            self.assertNotIn(ps.LUCIA_BUILD, have)
            self.assertNotIn(ps.LUCIA_SLIDER, have)
            layers = [shape[k] for k in have if k in shape]
            self.assertEqual(len(layers), len(set(layers)), "two kits on one body-shape layer")
        state = dict(playas._Entry(d).records[playas.FACE_RECORDS[0]]["kits"])
        self.assertEqual(state[0x4F23A9D1], playas.BASE_STATE)

    def test_other_looks_keep_her_upper_body_skin_and_lose_her_body_shape(self):
        for lid in ("mandy", "tal_sr", "valentina"):
            d = JsavDocument.parse(ps.jsav(extra=(ps.LUCIA_BUILD, ps.LUCIA_SLIDER)))
            playas.wear(d, lid, experimental=True)
            for key in playas.FACE_RECORDS:
                have = kits(d, key)
                self.assertIn(playas.UPPER_SKIN, have, lid)
                self.assertNotIn(ps.LUCIA_SLIDER, have, lid)
                self.assertNotIn(ps.LUCIA_BUILD, have, lid)

    def test_vicki_bun_is_cached_with_its_tints_on(self):
        entry = playas.data()["looks"]["vicki"]["cache"][0x49AC91C5]
        self.assertIn(playas._TINT255, entry)
        self.assertNotIn(playas._TINT0, entry)
        d = doc()
        playas.wear(d, "vicki", experimental=True)
        cache = playas._Entry(d).cache()
        bun = [x for x in cache if playas._kit_of(x) == 0x49AC91C5]
        if bun:
            self.assertIn(playas._TINT255, bun[0])

    def test_her_barber_hair_and_piercings_come_off_with_her_face(self):
        d = JsavDocument.parse(ps.jsav(extra=(ps.NOSE_RING, ps.EARRINGS)))
        wd = wardrobe_ids()[0]
        playas.wear(d, "mandy", experimental=True)
        for key in playas.FACE_RECORDS:
            have = kits(d, key)
            for k in (wd["style"], wd["colour"], ps.NOSE_RING, ps.EARRINGS):
                self.assertNotIn(k, have, hex(k))
        worn = kits(d, playas.WORN)
        self.assertNotIn(ps.NOSE_RING, worn)   # a face piercing comes out of the outfit she wears
        self.assertIn(ps.EARRINGS, worn)       # earrings are part of her outfit and stay

    def test_her_barber_row_comes_out_and_goes_back(self):
        d = doc()
        start = d.to_bytes()
        style = wardrobe_ids()[0]["style"]
        self.assertEqual([r["item"] for r in wardrobe.Closet(d, 0).barber["style"]], [style])
        r = playas.wear(d, "vicki", experimental=True)
        self.assertEqual(wardrobe.Closet(d, 0).barber["style"], [])
        self.assertEqual(r["kept"]["barberRows"]["rows"][0]["item"], f"{style:08x}")
        playas.put_back(d, json.loads(json.dumps(r["kept"])))
        self.assertEqual(d.to_bytes(), start)

    def test_her_barber_row_goes_back_as_a_new_row_when_the_inventory_moved_on(self):
        d = doc()
        style = wardrobe_ids()[0]["style"]
        r = playas.wear(d, "vicki", experimental=True)
        from xboxlab.save import arsenal
        w = arsenal._Writer(arsenal.InventoryView(d, 0))   # the game adds something meanwhile
        c = wardrobe.Closet(d, 0)
        w.add_row(1, c.wardrobe, wardrobe_ids()[0]["garments"][1], 0x12345678, 1, False)
        w.verify()
        playas.put_back(d, json.loads(json.dumps(r["kept"])))
        self.assertEqual([x["item"] for x in wardrobe.Closet(d, 0).barber["style"]], [style])

    def test_every_look_wears_and_puts_back_byte_for_byte(self):
        for lid in playas.data()["looks"]:
            d = doc()
            start = d.to_bytes()
            r = playas.wear(d, lid, experimental=True)
            self.assertEqual(playas.view(d)["wearing"], lid)
            reopened = JsavDocument.parse(d.to_bytes())
            playas.put_back(reopened, json.loads(json.dumps(r["kept"])))
            self.assertEqual(reopened.to_bytes(), start, lid)
            self.assertIsNone(playas.view(reopened)["wearing"])

    def test_keep_own_clothes(self):
        d = doc()
        garment = wardrobe_ids()[0]["garments"][1]
        playas.wear(d, "vicki", keep_clothes=True, experimental=True)
        worn = kits(d, playas.WORN)
        self.assertIn(garment, worn)
        vicki = playas.data()["looks"]["vicki"]
        for k, _ in vicki["outfit"]:
            self.assertNotIn(k, worn)
        self.assertEqual(playas.view(d)["wearing"], "vicki")

    def test_refusals(self):
        d = doc()
        with self.assertRaises(EditError) as c:
            playas.wear(d, "vicki")
        self.assertEqual(c.exception.code, "experimental_off")
        with self.assertRaises(EditError):
            playas.wear(d, "nobody", experimental=True)
        playas.wear(d, "vicki", experimental=True)
        before = d.to_bytes()
        with self.assertRaises(EditError) as c:
            playas.wear(d, "mandy", experimental=True)
        self.assertEqual(c.exception.code, "look_on")
        self.assertEqual(d.to_bytes(), before)
        for kw in ({"worn": False}, ):
            plain = doc(**kw)
            self.assertFalse(playas.view(plain)["available"])
            with self.assertRaises(EditError) as c:
                playas.wear(plain, "vicki", experimental=True)
            self.assertEqual(c.exception.code, "looks_layout")
        std = JsavDocument.parse(jsav())          # the standard test save has no render cache yet
        self.assertFalse(playas.view(std)["available"])

    def test_put_back_refuses_a_changed_save(self):
        d = doc()
        r = playas.wear(d, "vicki", experimental=True)
        wardrobe.undress(d, "lucia", experimental=True)
        before = d.to_bytes()
        with self.assertRaises(EditError) as c:
            playas.put_back(d, r["kept"])
        self.assertEqual(c.exception.code, "restore_mismatch")
        self.assertEqual(d.to_bytes(), before)

    def test_without_the_second_pointer(self):
        d = doc(pointers=False)
        start = d.to_bytes()
        r = playas.wear(d, "valentina", experimental=True)
        self.assertEqual(playas.view(d)["wearing"], "valentina")
        playas.put_back(d, r["kept"])
        self.assertEqual(d.to_bytes(), start)

    def test_session_keeps_the_copy_across_reopen_and_undo(self):
        root = Path(tempfile.mkdtemp())
        old = SaveSession.playas_root
        SaveSession.playas_root = root
        try:
            s = SaveSession(asav(body=ps.jsav()), "SARC0003", test_keys())
            start = s.edited_jsav()
            self.assertFalse(s.playas()["kept"])
            s.playas_edit("wear", {"look": "vicki", "experimental": True})
            self.assertTrue(s.playas()["kept"])
            self.assertEqual(len(list(root.iterdir())), 1)
            s.undo()
            self.assertEqual(s.edited_jsav(), start)
            s.playas_edit("wear", {"look": "vicki", "experimental": True})
            later = SaveSession(s.build_container(), "SARC0003", test_keys())   # written, closed, opened again
            self.assertEqual(later.playas()["wearing"], "vicki")
            later.playas_edit("putback", {})
            self.assertEqual(later.edited_jsav(), start)
            self.assertEqual(later.history[-1][0].label, "Play as")
            with self.assertRaises(EditError) as c:
                later.playas_edit("putback", {})
            self.assertEqual(c.exception.code, "restore_missing")   # her own look has no kept copy to put back
        finally:
            SaveSession.playas_root = old


class RealPeopleTests(unittest.TestCase):
    def test_only_sexyy_red_is_marked_real(self):
        looks = {l["id"]: l["realPerson"] for l in playas.view(doc())["looks"]}
        self.assertEqual(looks, {"mandy": False, "tal_sr": True, "valentina": False, "vicki": False})

    def test_real_person_look_never_keeps_lucias_clothes(self):
        d = doc()
        before = d.to_bytes()
        with self.assertRaises(EditError) as c:
            playas.wear(d, "tal_sr", keep_clothes=True, experimental=True)
        self.assertEqual(c.exception.code, "real_person")
        self.assertEqual(d.to_bytes(), before)
        d2 = doc()
        wardrobe.undress(d2, "lucia", experimental=True)     # undressed first, then the look: its own clothes go on
        playas.wear(d2, "tal_sr", experimental=True)
        outfit = {k for k, _ in playas.data()["looks"]["tal_sr"]["outfit"]}
        self.assertTrue(outfit <= set(kits(d2, playas.WORN)))

    def test_undress_refuses_while_a_real_person_look_is_on(self):
        d = doc()
        playas.wear(d, "tal_sr", experimental=True)
        self.assertTrue(playas.view(d)["wearingRealPerson"])
        before = d.to_bytes()
        with self.assertRaises(EditError) as c:
            wardrobe.undress(d, "lucia", experimental=True)
        self.assertEqual(c.exception.code, "real_person")
        self.assertEqual(d.to_bytes(), before)
        wardrobe.undress(d, "jason", experimental=True)      # Jason is a game character; still allowed

    def test_undress_still_works_on_fictional_looks(self):
        for lid in ("vicki", "mandy", "valentina"):
            d = doc()
            playas.wear(d, lid, experimental=True)
            self.assertFalse(playas.view(d)["wearingRealPerson"])
            wardrobe.undress(d, "lucia", experimental=True)


class UndressTests(unittest.TestCase):
    def test_takes_off_every_garment_and_undoes(self):
        d = JsavDocument.parse(jsav())
        start = d.to_bytes()
        for who in ("lucia", "jason"):
            r = wardrobe.undress(d, who, experimental=True)
            self.assertGreaterEqual(r["removed"], 1, r)
            looks = wardrobe.Looks(d)
            ch = 0 if who == "lucia" else 1
            for rec in looks.looks(ch):
                self.assertFalse([k for k, _ in rec["kits"] if wardrobe._is_clothing(k)], hex(rec["key"]))
            again = wardrobe.undress(d, who, experimental=True)
            self.assertIn("already wears no clothing", again["done"][0])
        self.assertNotEqual(d.to_bytes(), start)

    def test_hair_tattoos_and_saved_outfits_stay(self):
        d = JsavDocument.parse(jsav())
        lucia = wardrobe_ids()[0]
        wardrobe.undress(d, "lucia", experimental=True)
        base = next(r for r in wardrobe.Looks(d).looks(0) if r["key"] == 0x3DB5F65A)
        have = {k for k, _ in base["kits"]}
        self.assertTrue({lucia["style"], lucia["colour"], lucia["tattoo"]} <= have)
        slots = [r for r in wardrobe.Looks(d).entries[0]["records"] if r["key"] not in {x["key"] for x in
                                                                                       wardrobe.Looks(d).looks(0)}]
        self.assertTrue(any(k == lucia["garments"][1] for r in slots for k, _ in r["kits"]))

    def test_needs_experimental(self):
        d = JsavDocument.parse(jsav())
        with self.assertRaises(EditError) as c:
            wardrobe.undress(d, "lucia")
        self.assertEqual(c.exception.code, "experimental_off")

    def test_session_records_undo(self):
        s = SaveSession(asav(), "SARC0003", test_keys())
        start = s.edited_jsav()
        s.wardrobe_edit("undress", {"who": "lucia", "experimental": True})
        self.assertNotEqual(s.edited_jsav(), start)
        self.assertIn("clothing", s.history[-1][0].detail)
        s.undo()
        self.assertEqual(s.edited_jsav(), start)

    def test_unmarks_worn_rows(self):
        d = JsavDocument.parse(jsav())
        c = wardrobe.Closet(d, 0)
        row = next(r for r in c.rows if r["list"] == 4 and wardrobe._is_clothing(r["item"]))
        w = wardrobe._Writer(c.view)
        w.set_column(row["guid"], wardrobe.WEAR, 1)
        w.verify(c.view)
        r = wardrobe.undress(d, "lucia", experimental=True)
        self.assertGreaterEqual(r["unmarked"], 1)
        c = wardrobe.Closet(d, 0)
        wear = wardrobe._values(c.view.inv[wardrobe.LISTS[3]][wardrobe.WEAR])
        self.assertFalse(any(int(wear[x["pos"]] or 0) for x in c.rows if x["list"] == 4 and wardrobe._is_clothing(x["item"])))


if __name__ == "__main__":
    unittest.main()
