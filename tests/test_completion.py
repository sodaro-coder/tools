import json
import urllib.error
import unittest

import completion_save as cs

from xboxlab.save import completion as cp
from xboxlab.save import wardrobe
from xboxlab.save.arsenal import _unlock_entries
from xboxlab.save.jsav import EditError, JsavDocument
from xboxlab.save.names import joaat
from xboxlab.save.session import SaveSession

D = cp.data()


def doc(stuck=True):
    return JsavDocument.parse(cs.jsav(stuck))


def roundtrip(d):
    again = JsavDocument.parse(d.to_bytes())
    for s in again.sections:
        json.loads(s.text)
    return again


def board(d):
    return cp.Board(d)


def pct(d, key):
    line = next(l for l in D["lines"] if l["key"] == key)
    return board(d).get(cp.TPM, line["cat"])


class FormulaTests(unittest.TestCase):
    def test_float32_steps(self):
        self.assertAlmostEqual(cp.pct32(1, 3), 33.333336, places=5)
        self.assertEqual(cp.pct32(500, 300), 100.0)
        self.assertEqual(cp.pct32(0, 0), 0.0)
        self.assertAlmostEqual(cp.task_pct(1), 0.99, places=5)
        self.assertEqual(cp.task_pct(200), 100.0)

    def test_overall_is_the_weighted_float32_sum_in_screen_order(self):
        self.assertEqual(sum(l["weight"] for l in D["lines"]), 100)
        full = cp.overall_of([(l["weight"], 100.0) for l in D["lines"]])
        self.assertAlmostEqual(full, 100.0, places=4)
        self.assertEqual(cp.overall_of([(50, 40.0)]), 20.0)

    def test_data_file_holds_the_known_counts(self):
        self.assertEqual(len(D["lines"]), 35)
        self.assertEqual(len(D["stunts"]["stuntjumps"]["ids"]), 130)
        self.assertEqual(len(D["collectibles"]["hoops"]), 100)
        self.assertEqual(len(D["teleport"]), 28)
        self.assertEqual(len(D["challenges"]), 8)
        self.assertEqual(sum(1 for w in D["collectibles"]["watches"] if w["hideout"]), 8)


class ChecklistTests(unittest.TestCase):
    def test_reads_every_line_and_the_figure(self):
        c = cp.checklist(doc())
        self.assertTrue(c["available"])
        self.assertEqual(len(c["lines"]), 35)
        self.assertEqual(c["computed"], 20.0)
        self.assertEqual(c["stored"], 20.0)
        self.assertTrue(c["inStep"])
        story = c["lines"][0]
        self.assertEqual((story["key"], story["pct"], story["contribution"]), ("story", 40.0, 20.0))
        hoops = next(l for l in c["lines"] if l["key"] == "hoops")
        self.assertEqual((hoops["count"], hoops["feature"]), (0, "hoops"))

    def test_view_lists_every_panel(self):
        v = cp.view(doc())
        self.assertEqual(v["chapter"], {"known": True, "chapter": 4, "complete": [3]})
        for k in list(cp.FEATURES) + ["hideouts"]:
            self.assertIn(k, v["features"])

    def test_refresh_overall_writes_the_worked_out_figure(self):
        d = doc()
        p = cp.Plan(d)
        p.set(cp.TPM, 0, cp.ST, 7.5)
        p.finish(refresh=False)
        self.assertFalse(cp.checklist(d)["inStep"])
        r = cp.apply(d, "overall")
        self.assertTrue(r["done"])
        self.assertTrue(cp.checklist(roundtrip(d))["inStep"])


class StuntTests(unittest.TestCase):
    def test_completes_recorded_stunts_and_reports_the_rest(self):
        d = doc()
        r = cp.apply(d, "stunts")
        d = roundtrip(d)
        b = board(d)
        self.assertEqual(b.get("uniquestuntscompleted", "basejumps"), 25)
        self.assertEqual(b.get("uniquestuntscompleted", "stuntjumps"), cs.STUNT_JUMPS_PRESENT)
        self.assertEqual(b.get("uniquestuntscompleted", "totalstunts"), 25 + cs.STUNT_JUMPS_PRESENT)
        self.assertEqual(b.get("numfound", "basejumps"), 25)
        h = D["stunts"]["basejumps"]["ids"][0]
        self.assertEqual((b.get("found", h), b.get("completionstate", h), b.get("numtimescompleted", h)), (True, 1, 1))
        self.assertIn("127 stunt jumps the save hasn't recorded yet", r["missing"])
        self.assertIn("40 knife flights the save hasn't recorded yet", r["missing"])
        self.assertAlmostEqual(pct(d, "stunts"), cp.pct32(28, 300), places=5)
        self.assertTrue(cp.checklist(d)["inStep"])
        self.assertAlmostEqual(cp.checklist(d)["stored"], 20.0 + cp.pct32(28, 300) / 100, places=4)

    def test_only_the_chosen_kind(self):
        d = doc()
        cp.apply(d, "stunts", {"kinds": ["stuntjumps"]})
        self.assertEqual(board(d).get("uniquestuntscompleted", "basejumps"), 0)
        with self.assertRaises(EditError):
            cp.apply(d, "stunts", {"kinds": ["nope"]})


class HoopTests(unittest.TestCase):
    def test_scores_the_county_and_marks_pickups(self):
        d = doc()
        r = cp.apply(d, "hoops", {"now": 1765000000})
        d = roundtrip(d)
        b = board(d)
        n = len(cs.HOOP_COUNTY["hoops"])
        self.assertEqual(b.get("hoopscored", cs.HOOP_COUNTY["qual"]), n)
        self.assertEqual(b.get("hoopscored", "basketballhoopalllocations"), n)
        self.assertEqual(b.get("timesscored", "basketball"), n)
        self.assertEqual(b.get("streakbest", "basketballscore"), 1)
        self.assertFalse(b.get("challengescompleted", "basketball"))
        t = cp.Table(d, "U")
        i = t.at[joaat(f"basketballhoop{cs.HOOP_COUNTY['hoops'][0]}")]
        self.assertEqual((t.cols[cp.K_TIME][i], t.cols[cp.K_STATE][i]), (1, 5))
        self.assertIn("82 hoops the save hasn't recorded yet", r["missing"])
        self.assertAlmostEqual(pct(d, "hoops"), cp.pct32(n, 90), places=5)


class ActivityTests(unittest.TestCase):
    def test_meditation(self):
        d = doc()
        cp.apply(d, "meditation", {"character": "lucia"})
        b = board(d)
        self.assertEqual(b.get("uniquemeditations"), cs.MEDITATION_SPOTS)
        self.assertEqual(b.get("totalmeditations", 0, "charlucia"), cs.MEDITATION_SPOTS)
        self.assertAlmostEqual(pct(d, "meditation"), cp.pct32(cs.MEDITATION_SPOTS, 15), places=5)

    def test_arcade_starts_games_and_unlocks_their_cheats(self):
        d = doc()
        cp.apply(d, "arcade")
        d = roundtrip(d)
        b = board(d)
        self.assertEqual(b.get(0x40AF8ECA, 0, "arcadegameany"), 4)
        self.assertTrue(b.get("started", 0, "arcadegameany"))
        entries = _unlock_entries(d)
        self.assertTrue(all(entries[u][2] & 2 for u in cp.ARCADE_UNLOCKS))
        self.assertEqual(pct(d, "videogames"), 100.0)

    def test_races_and_groups(self):
        d = doc()
        cp.apply(d, "races")
        b = board(d)
        self.assertEqual(b.get("uniqueraceswon"), cs.RACES_PRESENT)
        g = D["activities"]["raceGroups"][0]
        self.assertEqual(b.get("uniqueraceswon", g["qual"]), g["size"])
        self.assertEqual(b.get("raceswon", D["activities"]["races"][0]), 1)

    def test_race_challenges_are_experimental(self):
        with self.assertRaises(EditError) as e:
            cp.apply(doc(), "racechallenges")
        self.assertEqual(e.exception.code, "experimental_off")
        d = doc()
        cp.apply(d, "racechallenges", {"experimental": True})
        self.assertEqual(board(d).get("numgoldmedals", "racechallenges"), 13)
        self.assertEqual(pct(d, "racechallenges"), 100.0)

    def test_ranges_gold_and_medal_counts(self):
        d = doc()
        cp.apply(d, "ranges")
        b = board(d)
        rg = D["activities"]["ranges"][0]
        owner = f"{rg['venue']}{rg['range']}range"
        self.assertEqual(b.get("highestmedal", "beginner", owner), 4)
        self.assertTrue(b.get("unlocked", "beginner", owner))
        self.assertEqual(b.get("shootingrangegoldmedals", 0, owner), 3)
        self.assertEqual(b.get("shootingrangegoldmedals", 0, rg["venue"]), 3)
        self.assertEqual(b.get("shootingrangegoldmedals"), 3)
        self.assertEqual(b.get("shootingrangetotalmedals"), 9)

    def test_pool_minigolf_drones_bret(self):
        d = doc()
        cp.apply(d, "pool")
        cp.apply(d, "minigolf")
        cp.apply(d, "drones")
        cp.apply(d, "bret", {"experimental": True})
        b = board(roundtrip(d))
        self.assertEqual(b.get("opponentsdefeated", "pool"), 3)
        self.assertEqual(b.get("golfcoursescompleted"), 1)
        dv = D["activities"]["droneVenues"][0]
        self.assertEqual(b.get("completionstate", "routea", dv), 3)
        self.assertEqual(b.get("droneracesroutescompleted"), 3)
        self.assertEqual(b.get("droneracesfound"), 1)
        self.assertEqual(b.get(cp.BRET), 15)
        self.assertEqual(pct(d, "bret"), 100.0)


class ChallengeTests(unittest.TestCase):
    def test_completes_menu_sets_only(self):
        d = doc()
        r = cp.apply(d, "challenges")
        d = roundtrip(d)
        sets = cp._challenge_sets(d)[2]
        self.assertTrue(all(c[cp.K_DONE] for s in sets[:2] for c in s[cp.K_CLIST]))
        self.assertEqual(sets[0][cp.K_CLIST][1][cp.K_PARAM], {"$type": "0x209f39e2"})
        self.assertFalse(sets[2][cp.K_CLIST][0][cp.K_DONE])  # not a menu set
        b = board(d)
        self.assertEqual(b.get("challengescompleted"), 5)
        self.assertEqual(b.get("challengescompleted", D["challenges"][0]["set"]), 2)
        self.assertEqual(r["done"], ["4 challenges (Combat 2, Criminal 2)"])


class CompendiumTests(unittest.TestCase):
    def test_animals_and_weapons(self):
        d = doc()
        cp.apply(d, "compendium")
        d = roundtrip(d)
        c = cp._compendium(d)[2]
        animals = c[1][1]
        self.assertEqual(len(animals[cp.K_DNAMES]["$data"]), 17)
        self.assertEqual(len(animals[cp.K_DFLAGS]["$data"]), 17)
        weapons = c[5][1]
        self.assertEqual(weapons[cp.K_DNAMES]["$content"], "int_array")
        self.assertEqual(len(weapons[cp.K_DNAMES]["$data"]), 77)
        self.assertEqual(c[3][1][cp.K_DNAMES], {"$content": "int_array"})  # vehicles untouched
        b = board(d)
        self.assertGreater(b.get("studied", "animals"), 0)
        self.assertGreater(b.get("studied", 0x8DC8C123), 0)

    def test_vehicles_need_experimental(self):
        with self.assertRaises(EditError):
            cp.apply(doc(), "compendium", {"types": ["vehicles"]})
        d = doc()
        cp.apply(d, "compendium", {"types": ["vehicles"], "experimental": True})
        self.assertEqual(len(cp._compendium(d)[2][3][1][cp.K_DNAMES]["$data"]), 176)


class RobberyTests(unittest.TestCase):
    def test_only_locations_with_map_state_unless_experimental(self):
        d = doc()
        r = cp.apply(d, "robberies")
        d = roundtrip(d)
        fs = cp._flagstate(d)[2]
        self.assertEqual(len(fs), 2)
        self.assertEqual(fs[0][cp.K_FFLAGS], cp.HIT | cp.FULL | cp.TILLS | cp.SAFE | cp.VAULT)
        self.assertEqual(fs[1][cp.K_FFLAGS], 7)
        self.assertTrue(any("no map state" in m for m in r["missing"]))
        b = board(d)
        q = D["robberies"]["types"][cs.ROBBERY_ENTRY["type"]]["qual"]
        self.assertEqual(b.get(cp.LOCATIONS_HIT, q), 1)
        self.assertEqual(b.get(cp.LOCATIONS_HIT, "bankrobbery"), 1)
        self.assertEqual(b.get("robbedvaultsunique"), 1)
        self.assertEqual(b.get("robbedtills"), 1)

    def test_experimental_adds_map_state(self):
        d = doc()
        cp.apply(d, "robberies", {"experimental": True, "vaults": "likely"})
        d = roundtrip(d)
        fs = cp._flagstate(d)[2]
        self.assertEqual(len(fs), 1 + len(D["robberies"]["locations"]))
        self.assertTrue(all(isinstance(e[cp.K_FNAME], dict) for e in fs))
        self.assertEqual(board(d).get(cp.LOCATIONS_HIT, "bankrobbery"), 22)
        with self.assertRaises(EditError):
            cp.apply(doc(), "robberies", {"vaults": "likely"})


class CollectibleTests(unittest.TestCase):
    def test_magazines_and_watches_skip_hideout_watches(self):
        d = doc()
        r = cp.apply(d, "collectibles", {"now": 1765000123})
        d = roundtrip(d)
        t = cp.Table(d, "U")
        mag = int(D["collectibles"]["magazines"][0], 16)
        self.assertEqual(t.cols[cp.K_STATE][t.at[mag]], 5)
        self.assertEqual(t.cols[cp.K_TIME][t.at[mag]], 1)
        normal = [w for w in D["collectibles"]["watches"][:6] if not w["hideout"]]
        hideout = [w for w in D["collectibles"]["watches"][:6] if w["hideout"]]
        for w in normal:
            self.assertEqual(t.cols[cp.K_TIME][t.at[int(w["id"], 16)]], 1765000123)
        for w in hideout:
            self.assertEqual(t.cols[cp.K_STATE][t.at[int(w["id"], 16)]], 0)
        self.assertEqual(t.cols[cp.K_STATE][t.at[0x0BADBEEF]], 5)
        self.assertEqual(board(d).get("numcollected", "collectibles"), len(normal))
        self.assertAlmostEqual(pct(d, "magazines"), cp.pct32(24, 30), places=5)
        self.assertAlmostEqual(pct(d, "styles"), cp.pct32(len(normal), 70), places=5)
        self.assertTrue(any("watches keys" in m for m in r["missing"]))

    def test_cards_are_experimental(self):
        with self.assertRaises(EditError):
            cp.apply(doc(), "collectibles", {"kinds": ["cards"]})
        d = doc()
        cp.apply(d, "collectibles", {"kinds": ["cards"], "experimental": True, "now": 5})
        t = cp.Table(d, "I")
        self.assertEqual(t.cols[cp.K_FOUND], [1, 1, 1])
        self.assertEqual(board(d).get("numcollected", "collectiblecards"), 3)


class StoryTests(unittest.TestCase):
    def test_raul_softlock_fix(self):
        d = doc()
        self.assertEqual(cp.raul_status(d)["state"], "stuck")
        with self.assertRaises(EditError):
            cp.apply(d, "raul")
        before = cp.checklist(d)["stored"]
        cp.apply(d, "raul", {"experimental": True})
        d = roundtrip(d)
        self.assertEqual(cp.raul_status(d)["state"], "armed")
        _, _, cmds, nodes = cp._flow(d)
        ids = [cp.s32(c[cp.K_ID]) for c in cmds]
        self.assertEqual(ids, sorted(ids))
        self.assertIn(cp.RAUL_STEP, ids)
        new = next(c for c in cmds if c[cp.K_ID] == cp.RAUL_STEP)
        self.assertEqual(list(new), [cp.K_ID, cp.K_ACT, cp.K_TRIG])
        self.assertEqual((new[cp.K_ACT], new[cp.K_TRIG]), (1, 0))
        self.assertNotIn(cp.RAUL_STEP, [n[cp.K_ID] for n in nodes])
        self.assertEqual(len(nodes), 2)
        self.assertEqual(cp.checklist(d)["stored"], before)
        with self.assertRaises(EditError):
            cp.apply(d, "raul", {"experimental": True})

    def test_raul_not_offered_without_the_stuck_step(self):
        self.assertEqual(cp.raul_status(doc(stuck=False))["state"], "no_sign")

    def test_collab_is_offered_again(self):
        d = doc()
        self.assertEqual(cp.collab_status(d)["state"], "missed")
        cp.apply(d, "collab", {"mode": "delivered"})
        d = roundtrip(d)
        st = cp.collab_status(d)
        self.assertEqual((st["state"], st["flags"]), ("opened", 131075))
        self.assertEqual(cp._posts(d)[2][0][cp.K_PFLAGS], 65537)
        with self.assertRaises(EditError):
            cp.apply(d, "collab")

    def test_dumpster_lawyer_comes_back(self):
        d = doc()
        with self.assertRaises(EditError):
            cp.apply(d, "encounters")
        cp.apply(d, "encounters", {"experimental": True})
        _, _, names_, times = cp._cooldowns(roundtrip(d))
        self.assertEqual(times, [0, 4294967295, 120])

    def test_teleport_to_a_save_spot_and_custom(self):
        d = doc()
        spot = D["teleport"][5]
        cp.apply(d, "teleport", {"spot": spot["id"]})
        d = roundtrip(d)
        pos = cp._positions(d)
        for which in ("ped", "spawn"):
            self.assertAlmostEqual(pos[which][2]["$x"], spot["x"], places=5)
            self.assertAlmostEqual(pos[which][2]["$z"], spot["z"], places=5)
        with self.assertRaises(EditError):
            cp.apply(d, "teleport", {"custom": {"x": 1, "y": 2, "z": 3}})
        with self.assertRaises(EditError):
            cp.apply(d, "teleport", {"custom": {"x": 99999, "y": 2, "z": 3}, "experimental": True})
        cp.apply(d, "teleport", {"custom": {"x": "10.5", "y": "-20", "z": "3"}, "experimental": True})
        self.assertEqual(cp.teleport_status(d)["position"], {"x": 10.5, "y": -20.0, "z": 3.0})

    def test_hideout_watch_repair(self):
        d = doc()
        loc = D["hideouts"]["locations"][cs.HIDEOUT]
        h = next(x for x in cp.hideouts_status(d)["hideouts"] if x["id"] == cs.HIDEOUT)
        self.assertEqual(h["state"], "not_owned")
        wardrobe.add_items(d, loc["who"], [h["garment"]])
        h = next(x for x in cp.hideouts_status(d)["hideouts"] if x["id"] == cs.HIDEOUT)
        self.assertEqual(h["state"], "stuck")
        with self.assertRaises(EditError):
            cp.apply(d, "hideouts", {"hideouts": [cs.HIDEOUT]})
        r = cp.apply(d, "hideouts", {"hideouts": [cs.HIDEOUT], "experimental": True})
        self.assertTrue(r["done"])
        d = roundtrip(d)
        h = next(x for x in cp.hideouts_status(d)["hideouts"] if x["id"] == cs.HIDEOUT)
        self.assertEqual(h["state"], "not_owned")


class SafetyTests(unittest.TestCase):
    def test_a_failed_check_leaves_the_save_untouched(self):
        d = doc()
        before = d.to_bytes()

        def broken(p, opts):
            p.set("uniquestuntscompleted", "basejumps", cp.ST, 9)
            p.checks.append(lambda: (_ for _ in ()).throw(EditError("verify_failed", "x")))
            return ["x"]
        cp.FEATURES["_broken"] = {"label": "x", "status": lambda doc: {}, "apply": broken}
        try:
            with self.assertRaises(EditError):
                cp.apply(d, "_broken")
        finally:
            del cp.FEATURES["_broken"]
        self.assertEqual(d.to_bytes(), before)

    def test_unknown_feature(self):
        with self.assertRaises(EditError):
            cp.apply(doc(), "nope")

    def test_everything_safe_at_once_then_again_changes_nothing(self):
        d = doc()
        r = cp.apply(d, "all", {"now": 1})
        self.assertTrue(r["done"])
        d = roundtrip(d)
        c = cp.checklist(d)
        self.assertTrue(c["inStep"])
        self.assertGreater(c["computed"], 25)
        once = d.to_bytes()
        cp.apply(d, "all", {"now": 1})
        self.assertEqual(d.to_bytes(), once)

    def test_saves_without_the_sections_report_instead_of_failing(self):
        import synthetic_save as ss
        d = JsavDocument.parse(ss.jsav())
        v = cp.view(d)
        self.assertFalse(v["features"]["challenges"]["available"])
        self.assertEqual(v["features"]["raul"]["state"], "unknown")
        self.assertFalse(v["features"]["teleport"]["available"])
        r = cp.apply(d, "stunts")
        self.assertEqual(r["done"], [])
        self.assertTrue(r["missing"])
        with self.assertRaises(EditError):
            cp.apply(d, "challenges")
        # "every safe category" skips a section the game hasn't written yet and lists it, instead of failing
        r = cp.apply(d, "all", {"now": 1})
        self.assertTrue(any(m.startswith("Challenges:") for m in r["missing"]), r["missing"])


class SessionTests(unittest.TestCase):
    def test_changes_history_and_undo(self):
        s = SaveSession(cs.jsav(), "synthetic", None)
        r = s.completion_edit({"feature": "stunts"})
        self.assertTrue(r["done"])
        self.assertEqual(s.history[-1][0].label, "Completion")
        self.assertIn("Stunts", s.history[-1][0].detail)
        self.assertEqual(cp.Board(s.doc).get("uniquestuntscompleted", "basejumps"), 25)
        self.assertTrue(s.undo())
        self.assertEqual(cp.Board(s.doc).get("uniquestuntscompleted", "basejumps"), 0)
        s.completion_edit({"feature": "stunts"})
        n = len(s.history)
        s.completion_edit({"feature": "stunts"})
        self.assertEqual(len(s.history), n)  # nothing changed, nothing recorded
        self.assertIn("checklist", s.completion())


if __name__ == "__main__":
    unittest.main()


class RouteTests(unittest.TestCase):
    def test_completion_routes_and_undo(self):
        import urllib.request
        from xboxlab import server
        httpd = server.serve(0)
        base = f"http://127.0.0.1:{httpd.server_address[1]}"

        def call(method, path, body=None):
            data = body if isinstance(body, bytes) or body is None else json.dumps(body).encode()
            req = urllib.request.Request(base + path, data=data, method=method,
                                         headers={"X-STUMF-Token": server.STATE.token})
            try:
                with urllib.request.urlopen(req) as res:
                    return res.status, json.loads(res.read())
            except urllib.error.HTTPError as err:
                return err.code, json.loads(err.read() or b"{}")
        try:
            status, summary = call("POST", "/api/save/open?name=SARC0003", cs.jsav())
            self.assertEqual(status, 200, summary)
            status, view = call("GET", "/api/save/completion")
            self.assertEqual((status, view["checklist"]["computed"]), (200, 20.0))
            status, r = call("POST", "/api/save/completion", {"feature": "hoops"})
            self.assertEqual(status, 200, r)
            self.assertEqual(r["summary"]["changes"][-1]["label"], "Completion")
            self.assertGreater(r["completion"]["checklist"]["computed"], 20.0)
            status, bad = call("POST", "/api/save/completion", {"feature": "raul"})
            self.assertEqual((status, bad["error"]), (400, "experimental_off"))
            call("POST", "/api/save/undo")
            status, view = call("GET", "/api/save/completion")
            self.assertEqual(view["checklist"]["computed"], 20.0)
            call("POST", "/api/save/close")
        finally:
            httpd.shutdown()
            httpd.server_close()
