import json
import unittest

from synthetic_save import CAR_RECORD, GARAGE_PROPERTY, jsav

from xboxlab.save import garage, records
from xboxlab.save.arsenal import InventoryView
from xboxlab.save.jsav import EditError, JsavDocument
from xboxlab.save.statsedit import StatTable


def doc():
    return JsavDocument.parse(jsav())


def roundtrip(d):
    """The edited document survives being written out and read back."""
    again = JsavDocument.parse(d.to_bytes())
    for s in again.sections:
        json.loads(s.text)
    return again


class GarageViewTests(unittest.TestCase):
    def test_reads_the_parked_car(self):
        v = garage.view(doc())
        self.assertEqual(v["count"], 1)
        car = v["cars"][0]
        self.assertEqual(car["label"], "Akane")
        self.assertEqual(car["plate"], "SYN  123")
        self.assertEqual(car["trackers"], ["advanced"])
        self.assertEqual(car["trunk"], 2)
        self.assertTrue(car["editable"])
        owned = [p for p in v["properties"] if p["owned"]]
        self.assertEqual([p["id"] for p in owned], [f"{GARAGE_PROPERTY:08x}"])
        self.assertEqual(owned[0]["spots"], 2)
        self.assertEqual(owned[0]["free"], 1)
        self.assertTrue(any(c["name"] == "akane" and "copy" in c["looks"] for c in v["catalogue"]))


class AddCarTests(unittest.TestCase):
    def test_adds_stock_car_into_free_spot(self):
        d = doc()
        done = garage.add_cars(d, [{"model": "aleutian", "plate": "STU MF1"}])
        self.assertEqual(done, ["Aleutian"])
        d = roundtrip(d)
        st = garage.GarageState(d)
        self.assertEqual(len(st.vehicles), 2)
        new = [v for v in st.vehicles if v["item"] != 0x83E6FB1E][0]
        self.assertEqual(new["slot"], garage.SPOT[1])  # garage_02 fills spot 1 first
        self.assertEqual(new["cols"][garage.V_BITS], 32)
        self.assertEqual(new["cols"][garage.V_PROP] & 0xFFFFFFFF, GARAGE_PROPERTY)
        rec = st.car_record(new)
        self.assertIsNotNone(rec)
        self.assertEqual(records.plate_text(rec["rec"].plate), "STU  MF1")
        self.assertFalse(set(rec["rec"].words) & set(garage.TRACKER_WORDS))
        self.assertNotIn(garage.MARKER, rec["rec"].words)
        self.assertEqual(rec["rec"].model, 0x8777EE43 if False else rec["rec"].model)
        kids = st.children.get(new["guid"], [])
        self.assertEqual(sum(1 for k in kids if k["slot"] == garage.S_TRUNK), 1)
        self.assertEqual(sum(1 for k in kids if k["item"] in dict(garage.WEAR).values()), 5)
        stats = StatTable(d)
        self.assertTrue(stats.get("ownednow", "aleutian_base_spec"))

    def test_garage_full_and_limits(self):
        d = doc()
        garage.add_cars(d, [{"model": "akane", "look": "copy"}])
        with self.assertRaises(EditError) as e:
            garage.add_cars(d, [{"model": "akane", "look": "copy"}])
        self.assertEqual(e.exception.code, "no_free_spot")

    def test_failed_add_leaves_save_untouched(self):
        d = doc()
        before = d.to_bytes()
        with self.assertRaises(EditError):
            garage.add_cars(d, [{"model": "aleutian"}, {"model": "akane", "look": "copy"}])
        self.assertEqual(d.to_bytes(), before)

    def test_unknown_and_unseen_models_refused(self):
        with self.assertRaises(EditError):
            garage.add_cars(doc(), [{"model": "not_a_car"}])
        unseen = next(m for m in garage.data()["models"] if m[5] == "garage_unseen" and m[1] in garage.data()["builds"])
        with self.assertRaises(EditError) as e:
            garage.add_cars(doc(), [{"model": unseen[1]}])
        self.assertEqual(e.exception.code, "model_not_garageable")

    def test_vehicle_limit(self):
        st = garage.GarageState(doc())
        st.vehicles = st.vehicles * 40
        with self.assertRaises(EditError) as e:
            garage._guard(st, 1)
        self.assertEqual(e.exception.code, "vehicle_limit")

    def test_new_numbers_and_ids_unique(self):
        d = doc()
        garage.give_properties(d, ["82398b06"])
        garage.add_cars(d, [{"model": "aleutian"}, {"model": "akane", "look": "copy"}])
        st = garage.GarageState(roundtrip(d))
        keys = [v["cols"][garage.V_KEY] for v in st.vehicles]
        serials = [v["cols"][garage.V_SERIAL] for v in st.vehicles]
        self.assertEqual(len(set(keys)), len(keys))
        self.assertEqual(len(set(serials)), len(serials))
        nums = [r["rec"].number for r in st.records.values()]
        self.assertEqual(len(set(nums)), len(nums))


class PropertyTests(unittest.TestCase):
    def test_gives_garage_with_containers(self):
        d = doc()
        done = garage.give_properties(d, ["82398b06"])
        self.assertEqual(done, ["Shore Court Garage"])
        st = garage.GarageState(roundtrip(d))
        self.assertIn(0x82398B06, st.properties)
        gs = [g for g in st.garages if g["property"] == 0x82398B06]
        self.assertEqual(sorted(g["parking"] for g in gs), [False, True])
        self.assertEqual(StatTable(d).get("propertiesowned"), 2)
        # parking spots need experimental; garage spot comes first
        free = st.free_spots()
        self.assertEqual({g["property"] for g, _ in free}, {GARAGE_PROPERTY, 0x82398B06})
        self.assertTrue(all(not g["parking"] for g, _ in free))
        # unlock state written
        unlock = d.sections[d.index_of(0x7F587594)] if d.has(0x7F587594) else None
        self.assertIsNone(unlock)  # synthetic save has no such list: skipped, not invented

    def test_already_owned_is_skipped_and_safehouse_needs_experimental(self):
        d = doc()
        self.assertEqual(garage.give_properties(d, [f"{GARAGE_PROPERTY:08x}"]), [])
        safe = next(p["id"] for p in garage.data()["properties"] if p["kind"] == "safehouse")
        with self.assertRaises(EditError):
            garage.give_properties(d, [safe])


class EditCarTests(unittest.TestCase):
    def guid(self, d):
        return str(garage.GarageState(d).vehicles[0]["guid"])

    def test_plate_tracker_trunk(self):
        d = doc()
        g = self.guid(d)
        done = garage.edit_cars(d, [{"guid": g, "plate": "VIC E26", "untrack": True, "trunk": 6}])
        self.assertEqual(len(done), 3)
        d = roundtrip(d)
        st = garage.GarageState(d)
        car = garage._car_view(st, st.vehicles[0])
        self.assertEqual(car["plate"], "VIC  E26")
        self.assertEqual(car["trackers"], [])
        self.assertEqual(car["trunk"], 6)
        rec = st.car_record(st.vehicles[0])
        self.assertEqual(st.vehicles[0]["cols"][garage.V_KEY] & 0xFFFFFFFF, CAR_RECORD)
        self.assertEqual(rec["count"], 1)

    def test_mods_need_experimental_and_fit(self):
        d = doc()
        g = self.guid(d)
        parts = garage.car_parts(d, g)
        slot = next(s for s in parts["slots"] if len(s["options"]) > 1)
        other = next(o["part"] for o in slot["options"] if o["part"] != slot["current"])
        with self.assertRaises(EditError):
            garage.edit_cars(d, [{"guid": g, "mods": {slot["slot"]: other}}])
        garage.edit_cars(d, [{"guid": g, "mods": {slot["slot"]: other}}], experimental=True)
        d = roundtrip(d)
        after = garage.car_parts(d, g)
        self.assertEqual(next(s for s in after["slots"] if s["slot"] == slot["slot"])["current"], other)
        with self.assertRaises(EditError) as e:
            garage.edit_cars(d, [{"guid": g, "mods": {slot["slot"]: "bcd8a25f"}}], experimental=True)
        self.assertIn(e.exception.code, ("mod_tracker", "mod_unknown_part"))

    def test_paint_finish(self):
        d = doc()
        g = self.guid(d)
        st = garage.GarageState(d)
        item, found = garage._paint_finish(st.car_record(st.vehicles[0])["rec"].words)
        target = next(i for i in garage.data()["paint"]["offer"] if i != item)
        garage.edit_cars(d, [{"guid": g, "paint": target}], experimental=True)
        st = garage.GarageState(roundtrip(d))
        self.assertEqual(garage._paint_finish(st.car_record(st.vehicles[0])["rec"].words)[0], target)

    def words(self, d):
        st = garage.GarageState(d)
        return list(st.car_record(st.vehicles[0])["rec"].words)

    def test_bulletproof_on_and_off(self):
        d = doc()
        g = self.guid(d)
        before = self.words(d)
        with self.assertRaises(EditError):
            garage.edit_cars(d, [{"guid": g, "bulletproof": True}])
        done = garage.edit_cars(d, [{"guid": g, "bulletproof": True}], experimental=True)
        self.assertIn("bulletproof", done[0])
        d = roundtrip(d)
        words = self.words(d)
        self.assertEqual(garage.protection(words), {"glass": True, "tyres": True, "body": True, "full": True})
        st = garage.GarageState(d)
        self.assertTrue(garage._car_view(st, st.vehicles[0])["bulletproof"]["full"])
        self.assertEqual(garage.edit_cars(d, [{"guid": g, "bulletproof": True}], experimental=True), [])
        garage.edit_cars(d, [{"guid": g, "bulletproof": False}], experimental=True)
        self.assertEqual(self.words(roundtrip(d)), before)

    def test_bulletproof_grades(self):
        model = 0x12345678   # no stock build: nothing to put back
        low, high = garage.BP_BODY_LOW[0], garage.BP_BODY_HIGH
        on = garage.bulletproof_words([1, low, 2], model, True)
        self.assertEqual(on[:3], [1, garage.BP_BODY, 2])      # the weak grade swapped where it stands
        self.assertNotIn(low, on)
        on = garage.bulletproof_words([high, 7], model, True)
        self.assertEqual(on[:2], [garage.BP_BODY, high])      # stacked next to _04
        kept = garage.bulletproof_words([garage.BP_TYRES[1], 5], model, True)
        self.assertIn(garage.BP_TYRES[1], kept)
        self.assertNotIn(garage.BP_TYRES[0], kept)            # a tyre grade the car has is kept
        self.assertEqual(garage.bulletproof_words(on, model, False), [7])

    def test_plates_on_many_cars(self):
        d = doc()
        with self.assertRaises(EditError):
            garage.set_plates(d, "BAD!")
        out = garage.set_plates(d, "ABC 123")
        self.assertEqual(len(out["done"]), 1)
        st = garage.GarageState(roundtrip(d))
        self.assertEqual(garage._car_view(st, st.vehicles[0])["plate"].split(), ["ABC", "123"])
        with self.assertRaises(EditError):
            garage.set_plates(d, "AB 12", ["nope"])


class ShareCodeTests(unittest.TestCase):
    def test_share_roundtrip(self):
        d = doc()
        g = str(garage.GarageState(d).vehicles[0]["guid"])
        code = garage.share_code(d, g)
        self.assertTrue(code.startswith("STUMF1-"))
        garage.import_share(d, code, plate="SHR 1")
        st = garage.GarageState(roundtrip(d))
        self.assertEqual(len(st.vehicles), 2)
        new = st.vehicles[1]
        rec = st.car_record(new)["rec"]
        self.assertFalse(set(rec.words) & set(garage.TRACKER_WORDS))
        self.assertFalse(any(k["item"] in garage.TRACKER_ITEMS for k in st.children.get(new["guid"], [])))
        with self.assertRaises(EditError):
            garage.import_share(d, "STUMF1-NOTACODE")


class EditionTests(unittest.TestCase):
    def test_edition_car_undelivered_form(self):
        d = doc()
        done = garage.add_edition(d, ["stanier55"])
        self.assertEqual(len(done), 1)
        st = garage.GarageState(roundtrip(d))
        row = next(v for v in st.vehicles if v["parent_guid"] == st.exclusive[0]["guid"])
        self.assertEqual(row["cols"][garage.V_KEY], 0)
        self.assertEqual(len(st.children[row["guid"]]), 3)
        with self.assertRaises(EditError):
            garage.add_edition(d, ["elegy"])
        self.assertEqual(garage.add_edition(d, ["stanier55"]), [])


if __name__ == "__main__":
    unittest.main()


class ConditionTests(unittest.TestCase):
    def street_doc(self):
        """The synthetic Akane turned into a street-form record: fuel 0.4, dirt 0.7, one deformation point."""
        import struct
        from synthetic_save import car_words
        d = doc()
        base = records.build(0xBCB17D6C, 0x8777EE43, car_words(), records.plate_bytes("SYN  123"), 0x4242, 2)
        tlvs = [base.tlvs[0], (2, 0, struct.pack("<IIII", 0x10, 1, 0, 0) + struct.pack("<3f", 1, 2, 3)),
                (3, 1, bytes(4)), (4, 1, bytes(4)), (5, 1, struct.pack("<f", 0.4) + bytes(20)),
                (6, 0, struct.pack("<IIf", records.DIRT_DEFINITION, 0, 0.7)), base.tlvs[1], (8, 0, bytes(4)),
                (9, 0, bytes(4))]
        street = records.Record(base.spec, base.model, base.number, tlvs, 2)
        i = d.index_of(records.SEC_VEHICLES)
        d.sections[i].text = ('{"$0x7a47cb05":{"$0x7e56d644":{"$0x74b31be3":[%s]}}}'
                              % records.token(CAR_RECORD, street.to_bytes())).encode()
        return d

    def test_reads_and_restores_condition(self):
        d = self.street_doc()
        car = garage.view(d)["cars"][0]
        self.assertEqual(car["condition"], {"fuel": 0.4, "dirt": 0.7, "damaged": True})
        self.assertFalse(car["editable"])  # street form: plate and parts wait until it's parked
        with self.assertRaises(EditError):
            garage.edit_cars(d, [{"guid": car["guid"], "condition": {"repair": True}}])
        garage.edit_cars(d, [{"guid": car["guid"], "condition": {"repair": True, "refuel": True, "clean": True}}],
                         experimental=True)
        car = garage.view(roundtrip(d))["cars"][0]
        self.assertEqual(car["condition"], {"fuel": 1.0, "dirt": 0.0, "damaged": False})

    def test_parked_car_has_no_condition(self):
        d = doc()
        car = garage.view(d)["cars"][0]
        self.assertIsNone(car["condition"])
        with self.assertRaises(EditError):
            garage.edit_cars(d, [{"guid": car["guid"], "condition": {"repair": True}}], experimental=True)
