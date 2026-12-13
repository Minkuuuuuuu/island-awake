"""Checks for the demo server's rules. Standard library only:

    python3 -m unittest discover -s server/tests
"""
import json
import sys
import threading
import unittest
import urllib.request
from datetime import date, datetime
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import demo_server as ds  # noqa: E402


class FxFor(unittest.TestCase):
    def test_rain_wins(self):
        self.assertEqual(ds.fx_for("spring", True), "rain")
        self.assertEqual(ds.fx_for("night", True), "rain")

    def test_each_scene(self):
        expected = {"snow": "snow", "christmas": "snow", "spring": "petals", "summer": "seeds",
                    "autumn": "leaves", "night": "stars", "spring_festival": "fireworks", "winter": "none"}
        for scene, fx in expected.items():
            self.assertEqual(ds.fx_for(scene, False), fx, scene)

    def test_unknown_scene_and_odd_raining(self):
        self.assertEqual(ds.fx_for("nowhere", False), "none")
        self.assertEqual(ds.fx_for("spring", "yes"), "petals")   # only True means rain


class Scenes(unittest.TestCase):
    def scene(self, text, state="calm"):
        now = datetime.strptime(text, "%Y-%m-%d %H:%M")
        return ds.scene_for(now, ds.season_of(now.date()), state)

    def test_seasons_by_month(self):
        self.assertEqual([ds.season_of(date(2026, m, 1)) for m in (1, 3, 6, 9, 12)],
                         ["winter", "spring", "summer", "autumn", "winter"])

    def test_christmas_first(self):
        self.assertEqual(self.scene("2026-12-24 23:00"), "christmas")       # before night
        self.assertEqual(self.scene("2026-12-25 03:00", "happy"), "christmas")
        self.assertEqual(self.scene("2026-12-26 12:00"), "winter")

    def test_spring_festival_window(self):
        self.assertEqual(self.scene("2027-02-05 22:00"), "spring_festival")  # the day before, at night
        self.assertEqual(self.scene("2027-02-12 12:00"), "spring_festival")  # the last of the eight days
        self.assertEqual(self.scene("2027-02-13 12:00"), "winter")
        self.assertEqual(self.scene("2027-02-04 12:00"), "winter")

    def test_years_outside_the_table(self):
        for year in (2025, 2031, 2099):
            self.assertEqual(self.scene(f"{year}-02-01 12:00"), "winter")

    def test_night_by_the_clock(self):
        self.assertEqual(self.scene("2026-07-15 18:29"), "summer")
        self.assertEqual(self.scene("2026-07-15 18:30"), "night")
        self.assertEqual(self.scene("2026-07-16 05:59"), "night")
        self.assertEqual(self.scene("2026-07-16 06:00"), "summer")
        self.assertEqual(self.scene("2026-01-10 20:00", "happy"), "night")   # night before snow

    def test_snow_is_winter_and_happy(self):
        self.assertEqual(self.scene("2026-01-10 14:00", "happy"), "snow")
        self.assertEqual(self.scene("2026-01-10 14:00", "missing"), "winter")
        self.assertEqual(self.scene("2026-07-10 14:00", "happy"), "summer")


class Days(unittest.TestCase):
    def test_off_unless_set(self):
        self.assertIsNone(ds.day_state(date(2026, 3, 4)))
        self.assertIsNone(ds.day_state(date(2026, 3, 4), "", ""))

    def test_set_dates(self):
        self.assertEqual(ds.day_state(date(2026, 3, 4), birthday="03-04"), "birthday")
        self.assertEqual(ds.day_state(date(2026, 9, 1), anniversary="09-01"), "anniversary")
        self.assertIsNone(ds.day_state(date(2026, 9, 2), anniversary="09-01"))


class Anim(unittest.TestCase):
    def test_defaults(self):
        clean = ds.anim_from(None)
        self.assertEqual(clean, {**ds.ANIM_DEFAULT, "offsets": {}})
        self.assertFalse(clean["fx_lock"])
        self.assertFalse(clean["fx_island"])

    def test_switches_only_take_bools(self):
        clean = ds.anim_from({"panda": False, "fx_lock": "yes", "other": True})
        self.assertFalse(clean["panda"])
        self.assertFalse(clean["fx_lock"])
        self.assertNotIn("other", clean)

    def test_offsets_are_clamped_and_filtered(self):
        clean = ds.anim_from({"offsets": {
            "widget_panda": {"dx": 500, "dy": -2.5, "scale": 9},
            "lock_fx": {"scale": 0.1, "dx": True},
            "nowhere": {"dx": 1},
            "hearts": {"dx": float("nan")},
            "island_fx": "big"}})
        self.assertEqual(clean["offsets"], {"widget_panda": {"dx": 60.0, "dy": -2.5, "scale": 2.0},
                                            "lock_fx": {"scale": 0.5}})

    def test_merge_keeps_what_was_there(self):
        first = ds.merged_anim(ds.anim_from({}), {"fx_lock": True, "offsets": {"lock_panda": {"dx": 2}}})
        second = ds.merged_anim(first, {"offsets": {"lock_panda": {"dy": -3}, "lock_fx": {"scale": 1.2}}})
        self.assertTrue(second["fx_lock"])
        self.assertEqual(second["offsets"]["lock_panda"], {"dx": 2.0, "dy": -3.0})
        self.assertEqual(second["offsets"]["lock_fx"], {"scale": 1.2})


class Island(unittest.TestCase):
    def setUp(self):
        self.saved = json.loads(json.dumps({k: v for k, v in ds.STATE.items()}))

    def tearDown(self):
        ds.STATE.clear()
        ds.STATE.update(self.saved)

    def test_hearts_follow_the_state(self):
        ds.STATE["island"] = {"state": "missing", "line": "有点想念。", "hide": False}
        self.assertTrue(ds.island_now(datetime(2026, 7, 15, 12, 0))["hearts"])
        ds.STATE["island"] = {"state": "happy", "line": "今天挺好。", "hide": False}
        self.assertFalse(ds.island_now(datetime(2026, 7, 15, 12, 0))["hearts"])

    def test_pinned_scene_and_fx(self):
        ds.STATE["scene"], ds.STATE["fx"] = "night", "none"
        island = ds.island_now(datetime(2026, 7, 15, 12, 0))
        self.assertEqual((island["scene"], island["fx"]), ("night", "none"))

    def test_shape(self):
        island = ds.island_now(datetime(2026, 7, 15, 12, 0))
        self.assertEqual(set(island), {"state", "line", "hide", "season", "scene", "fx", "hearts", "anim"})
        self.assertEqual((island["season"], island["scene"], island["fx"]), ("summer", "summer", "seeds"))


class OverHttp(unittest.TestCase):
    def test_island_anim_and_widget(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), ds.Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_address[1]}"

        def call(path, body=None):
            data = json.dumps(body).encode() if body is not None else None
            with urllib.request.urlopen(urllib.request.Request(base + path, data=data)) as answer:
                return json.loads(answer.read())
        try:
            self.assertEqual(call("/island", {"state": "rain"})["line"], ds.LINES["rain"])
            self.assertEqual(call("/anim", {"fx_island": True})["fx_island"], True)
            widget = call("/widget")
            self.assertEqual(widget["state"], "rain")
            self.assertTrue(widget["anim"]["fx_island"])
            self.assertEqual(call("/status?wait=0")["island"]["state"], "rain")
        finally:
            server.shutdown()


if __name__ == "__main__":
    unittest.main()
