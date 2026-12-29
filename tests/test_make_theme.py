"""Tests for make_theme.py: the art tables, the schedules, and every built variant's
theme.json against the firmware limits and the variant it claims to be.

    python3 -m unittest discover -s tests -v

stheme.py validate (run in CI) remains the authority on the format itself; these tests
catch the mistakes that still validate, such as a schedule that skips the :30 wave, a
Fahrenheit variant that fetches Celsius, or a theme creeping up on the layer limit.
"""
import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import make_theme as mt  # noqa: E402
from PIL import Image  # noqa: E402

# Firmware limits (smalltv-mod release images); see the themes docs, "Limits and storage".
MAX_LAYERS = 40
MAX_SHOW_RULES = 36
MAX_RULES_PER_LAYER = 4
MAX_MANIFEST_BYTES = 16 * 1024
MAX_FRAME_STOPS = 16
MAX_PACKAGE_FILES = 256          # theme.json, every image and every frame of every animation
MAX_COLOR_STOPS = 8
MAX_NAME_BYTES = 96
ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,48}$")
# Every frame of an animation repaints its whole rectangle through all the layers under it,
# and the TV draws large rectangles visibly slowly (a 240x160 snow curtain drew like a 90s
# image download). Keep every animation to about a quarter of the screen.
MAX_ANIMATION_AREA = 240 * 64


class Art(unittest.TestCase):
    def test_every_activity_has_a_group_of_frames_of_the_box_size(self):
        every = {**mt.ACTIVITIES, **mt.EXTRA_ACTIVITIES}
        self.assertEqual(sorted(every), list(range(len(every))))
        for g, fn in every.items():
            frames = fn()
            with self.subTest(activity=fn.__name__):
                self.assertEqual(len(frames), mt.GROUP, "the frame binding plays groups of this size")
                for fr in frames:
                    self.assertEqual(fr.size, (mt.BOX[2], mt.BOX[3]))

    def test_the_castaway_box_is_no_bigger_than_his_art(self):
        """Every change of frame repaints the whole box, empty space included."""
        boxes = [fr.getbbox() for fn in (*mt.ACTIVITIES.values(), *mt.EXTRA_ACTIVITIES.values(),
                                                    mt.frames_sleep) for fr in fn()]
        used = tuple(f(b[i] for b in boxes) for i, f in enumerate((min, min, max, max)))
        self.assertEqual(used, (0, 0, mt.BOX[2], mt.BOX[3]))

    def test_the_raft_grows_all_month(self):
        frames = mt.raft_frames()
        self.assertEqual(len(frames), len(mt.RAFT_DAYS))
        self.assertLessEqual(len(frames), MAX_FRAME_STOPS)
        self.assertEqual(mt.RAFT_DAYS[0], 1)
        self.assertEqual(list(mt.RAFT_DAYS), sorted(set(mt.RAFT_DAYS)))
        self.assertLessEqual(mt.RAFT_DAYS[-2], 28, "February gets to see the sail")
        self.assertLessEqual(mt.RAFT_DAYS[-1], 30, "and most months see it sink")
        self.assertEqual(len({f.tobytes() for f in frames}), len(frames), "every stage looks different")
        for fr in frames:
            self.assertLessEqual(fr.getbbox()[2], mt.BOX[0], "clear of the castaway's box")

    def test_every_edition_has_scene_sized_art(self):
        self.assertEqual(set(mt.EDITION_ART), {e for e in mt.EDITIONS if e})
        for edition, (fn, fps) in mt.EDITION_ART.items():
            frames = fn()
            with self.subTest(edition=edition):
                self.assertTrue(1 <= len(frames) <= 240)
                self.assertTrue(1 <= fps <= 15)
                for fr in frames:
                    self.assertEqual(fr.size, (120, 120), "overlays are full-scene, half-res")

    def test_rain_loops_without_a_jump(self):
        """Every step, the last frame back to the first included, moves the drops alike."""
        frames = [f.getchannel("A").load() for f in mt.rain_frames()]
        dy = mt.PRECIP_H // mt.RAIN_FRAMES
        dx = dy * 3 // 10
        for f, cur in enumerate(frames):
            nxt = frames[(f + 1) % len(frames)]
            # Pixels that stay on screen and above the faded rows in the next frame.
            drops = [(x, y) for y in range(mt.PRECIP_H - mt.PRECIP_FADE - dy)
                     for x in range(dx, 120) if cur[x, y]]
            with self.subTest(frame=f):
                self.assertTrue(drops)
                self.assertEqual([(x, y) for (x, y) in drops if not nxt[x - dx, y + dy]], [])


class Schedules(unittest.TestCase):
    def test_schedules(self):
        for name in ("MORNING", "DAYTIME", "WINDY", "LUNCH", "AFTERNOON", "EVENING", "PARTY"):
            stops = getattr(mt, name)
            ats = [s["at"] for s in stops]
            with self.subTest(schedule=name):
                self.assertLessEqual(len(stops), MAX_FRAME_STOPS)
                self.assertEqual(ats[0], 0, "starts on the hour")
                self.assertEqual(ats, sorted(set(ats)), "minutes rise and do not repeat")
                self.assertTrue(all(0 <= a <= 59 for a in ats))
                self.assertTrue(all(s["frame"] in mt.ACTIVITIES or name == "WINDY" and s["frame"] in mt.EXTRA_ACTIVITIES
                                    for s in stops))
                self.assertIn({"at": 30, "frame": mt.WAVE}, stops, "he waves at the :30 ship")
                self.assertIn({"at": 31, "frame": mt.STARS if name in ("EVENING", "PARTY") else mt.FISH}, stops,
                              "and stops waving when it has gone")


    def test_every_activity_is_in_a_schedule(self):
        used = {s["frame"] for n in ("MORNING", "DAYTIME", "LUNCH", "AFTERNOON", "EVENING") for s in getattr(mt, n)}
        self.assertEqual(used, set(mt.ACTIVITIES))


class Editions(unittest.TestCase):
    def test_ids_and_names(self):
        ids = [v[0] for v in mt.EDITIONS.values()]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(mt.EDITIONS[None][0], "island-time")
        for edition, (theme_id, name, hat, band) in mt.EDITIONS.items():
            with self.subTest(edition=edition):
                self.assertTrue(ID_RE.match(theme_id))
                if edition:
                    self.assertEqual(theme_id, "island-time-" + edition)
                    self.assertTrue(name.startswith("Island Time: "))
                for c in (hat, band):
                    self.assertTrue(len(c) == 3 and all(0 <= v <= 255 for v in c))

    def test_variant_names_are_unique(self):
        names = [mt.variant_name(v[0], u, c) for v in mt.EDITIONS.values() for u in mt.UNITS for c in mt.CLOCKS]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(mt.variant_name("island-time", "c", 12), "island-time",
                         "CI reads the version from sources/island-time/")
        self.assertEqual(mt.variant_name("island-time-lunar", "f", 24), "island-time-lunar-f-24h")


def rules(layer):
    return layer.get("show", [])


class BuiltThemes(unittest.TestCase):
    """Builds every edition in every variant once, into a temporary folder."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.built = {}
        with contextlib.redirect_stdout(io.StringIO()):
            for edition in mt.EDITIONS:
                for units in mt.UNITS:
                    for clock in mt.CLOCKS:
                        out = mt.build(edition, units, clock, dest=cls.tmp.name)
                        cls.built[(edition, units, clock)] = out

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def each(self):
        """(edition, units, clock), folder, theme.json text, parsed theme for every variant.
        Callers wrap each one in self.subTest(variant=folder.name)."""
        for key, out in self.built.items():
            raw = (out / "theme.json").read_text()
            yield key, out, raw, json.loads(raw)

    def test_all_variants_built(self):
        self.assertEqual(len(self.built), len(mt.EDITIONS) * len(mt.UNITS) * len(mt.CLOCKS))

    def test_firmware_limits(self):
        for _, out, raw, theme in self.each():
            with self.subTest(variant=out.name):
                layers = theme["layers"]
                self.assertLessEqual(len(raw.encode()), MAX_MANIFEST_BYTES)
                self.assertLessEqual(len(layers), MAX_LAYERS)
                self.assertLessEqual(sum(len(rules(l)) for l in layers), MAX_SHOW_RULES)
                ids = [l["id"] for l in layers]
                self.assertEqual(len(ids), len(set(ids)), "layer ids are unique")
                for l in layers:
                    self.assertTrue(ID_RE.match(l["id"]), l["id"])
                    self.assertLessEqual(len(rules(l)), MAX_RULES_PER_LAYER, l["id"])
                    for prop, b in l.get("bind", {}).items():
                        if prop == "frame" and "stops" in b:
                            self.assertLessEqual(len(b["stops"]), MAX_FRAME_STOPS, l["id"])
                        if prop == "color":
                            self.assertLessEqual(len(b["stops"]), MAX_COLOR_STOPS, l["id"])
                    for k in ("x", "y"):
                        if k in l:
                            self.assertTrue(-240 <= l[k] <= 479, f"{l['id']}.{k}")

    def test_package_file_count(self):
        """Every animation frame is a file of its own in the package."""
        for _, out, _, theme in self.each():
            with self.subTest(variant=out.name):
                files = {l["source"]: l.get("frames", 1) for l in theme["layers"] if "source" in l}
                self.assertLessEqual(1 + sum(files.values()), MAX_PACKAGE_FILES)

    def test_new_year_fireworks_last_until_one(self):
        """From 8 PM, past midnight; he stays up for them (test_one_castaway_at_every_hour)."""
        layer = next(l for l in json.loads((self.built[("newyear", "c", 12)] / "theme.json").read_text())["layers"]
                     if l["id"] == "newyear-fireworks")
        self.assertEqual(rules(layer), [{"source": "time.hour", "in": [[0, 0], [20, 23]]}])

    def test_sources_exist_with_the_declared_frame_counts(self):
        for _, out, _, theme in self.each():
            with self.subTest(variant=out.name):
                for l in theme["layers"]:
                    if l["type"] == "image":
                        self.assertTrue((out / l["source"]).is_file(), l["source"])
                    elif l["type"] == "animation":
                        frames = sorted((out / l["source"]).glob("*.png"))
                        self.assertEqual(len(frames), l["frames"], l["id"])
                        stops = l.get("bind", {}).get("frame", {})
                        if "group" in stops:
                            self.assertEqual(l["frames"] % stops["group"], 0, l["id"])
                            self.assertTrue(all(s["frame"] < l["frames"] // stops["group"]
                                                for s in stops["stops"]), l["id"])

    def test_identity(self):
        for (edition, units, clock), out, _, theme in self.each():
            with self.subTest(variant=out.name):
                theme_id, name, _, _ = mt.EDITIONS[edition]
                meta = theme["theme"]
                self.assertEqual(meta["id"], theme_id, "variants share their edition's id")
                self.assertEqual(meta["version"], mt.VERSION)
                self.assertTrue(meta["name"].startswith(name))
                self.assertEqual("F" in meta["name"][len(name):], units == "f")
                self.assertEqual("24h" in meta["name"], clock == 24)
                self.assertLessEqual(len(meta["name"].encode()), MAX_NAME_BYTES)
                self.assertEqual(out.name, mt.variant_name(theme_id, units, clock))

    def test_units(self):
        for (_, units, _), out, _, theme in self.each():
            with self.subTest(variant=out.name):
                url = theme["data"][0]["url"]
                self.assertEqual("temperature_unit=fahrenheit" in url, units == "f")
                temp = next(l for l in theme["layers"] if l["id"] == "temp")
                self.assertEqual(temp["value"], "{wx.temp}" + units.upper())
                stops = [s["at"] for s in temp["bind"]["color"]["stops"]]
                self.assertEqual(stops, sorted(stops))
                # warm from about 22 C / 72 F in both units
                self.assertEqual(stops[2], 22 if units == "c" else 72)

    def test_clock(self):
        for (_, _, clock), out, _, theme in self.each():
            with self.subTest(variant=out.name):
                by_id = {l["id"]: l for l in theme["layers"]}
                self.assertEqual(by_id["time"]["value"], "{HH}:{MM}" if clock == 24 else "{hh}:{MM}")
                self.assertEqual("ampm" in by_id, clock == 12)
                self.assertEqual(by_id["time-sh"]["value"], by_id["time"]["value"], "shadow matches")

    def test_edition_overlay(self):
        for (edition, _, _), out, _, theme in self.each():
            with self.subTest(variant=out.name):
                ids = {l["id"] for l in theme["layers"]}
                for other in mt.EDITION_ART:
                    self.assertEqual(other in ids, other == edition)
                self.assertEqual("july4-fireworks" in ids, edition == "july4")
                self.assertEqual("anniversary-fireworks" in ids, edition == "anniversary")
                self.assertEqual("newyear-fireworks" in ids, edition == "newyear")

    def test_one_castaway_at_every_hour(self):
        """Most are parked off-screen by their bindings, some are hidden by rules. In the everyday
        theme the wind picks between two of them."""
        def position(layer, prop, hour, wind):
            b = layer.get("bind", {}).get(prop)
            value = wind if b and b["source"] == "wx.wind" else hour
            if b is None or value is None:
                return layer[prop]
            (i0, i1), (o0, o1) = b["input"], b["output"]
            return o0 + (o1 - o0) * (min(max(value, i0), i1) - i0) // (i1 - i0)
        for (edition, _, _), out, _, theme in self.each():
            who = [l for l in theme["layers"] if l["id"] in ("morning", "daytime", "windy", "lunch", "afternoon", "evening", "late",
                                                            "sleeper")]
            for hour, wind in ((h, w) for h in (None, *range(24)) for w in (None, 5, mt.WIND_KMH - 1, mt.WIND_KMH, 80)):
                with self.subTest(variant=out.name, hour=hour, wind=wind):
                    seen = [l["id"] for l in who
                            if all(r.get("missing", False) if hour is None else
                                   any(a <= hour <= b for a, b in r["in"]) for r in rules(l))
                            and -l["width"] < position(l, "x", hour, wind) < 240
                            and -l["height"] < position(l, "y", hour, wind) < 240]
                    expected = ("daytime" if hour is None else "sleeper" if hour < 7 or hour > 21 else
                                "morning" if hour < 11 else "lunch" if hour == 12 else
                                "daytime" if hour < 15 else "afternoon" if hour < 17 else "evening")
                    if edition is None and expected == "daytime" and (wind or 0) >= mt.WIND_KMH:
                        expected = "windy"
                    if edition == "newyear" and hour in (20, 21, 22, 23, 0):
                        expected = "late"             # he stays up until 1 AM
                    elif edition in ("july4", "anniversary") and hour in (20, 21):
                        expected = "late"             # slower, for the fireworks' sake
                    self.assertEqual(seen, [expected])

    def test_animations_are_small(self):
        for _, out, _, theme in self.each():
            with self.subTest(variant=out.name):
                for l in theme["layers"]:
                    if l["type"] == "animation":
                        self.assertLessEqual(l["width"] * l["height"], MAX_ANIMATION_AREA, l["id"])

    def test_precipitation_falls_past_the_horizon_and_fades(self):
        horizon = mt.scr(mt.HORIZON)
        for _, out, _, theme in self.each():
            with self.subTest(variant=out.name):
                by_id = {l["id"]: l for l in theme["layers"]}
                for name in ("rain", "snow"):
                    l = by_id[name]
                    self.assertLess(l["y"], horizon)
                    self.assertGreater(l["y"] + l["height"], horizon, "no hard stop at the horizon")
                    for fr in sorted((out / l["source"]).glob("*.png")):
                        alpha = Image.open(fr).getchannel("A")
                        bottom = max(alpha.crop((0, alpha.height - 2, alpha.width, alpha.height)).getdata())
                        self.assertLess(bottom, 128, f"{fr.parent.name}/{fr.name} fades out at the bottom")

    def test_weather(self):
        for (edition, _, _), out, _, theme in self.each():
            with self.subTest(variant=out.name):
                data = theme["data"][0]
                url = data["url"]
                self.assertTrue(url.startswith("http://"), "https does not finish in the 3 s the TV allows")
                self.assertIn("wind_speed_10m", url)
                self.assertNotIn("wind_speed_unit", url, "wind stays in km/h; the threshold is in km/h")
                paths = {f["id"]: f["path"] for f in data["fields"]}
                self.assertEqual(paths["wind"], "current.wind_speed_10m")
                by_id = {l["id"]: l for l in theme["layers"]}
                self.assertEqual(by_id["wind"]["show"], [{"source": "wx.wind", "in": [[mt.WIND_KMH, 999]]}])
                self.assertEqual(by_id["rain"]["show"][0]["source"], "wx.code")
                # Christmas snows whatever the weather (once); the rest only when it snows
                self.assertEqual("show" in by_id["snow"], edition != "christmas")

    def test_only_the_visible_sky_is_drawn(self):
        """The TV reads every full-screen picture under an animation, covered or not, on each
        of its frames: three hidden skies made the rain at night crawl."""
        def holds(rule, values):
            v = values.get(rule["source"])
            return rule.get("missing", False) if v is None else any(a <= v <= b for a, b in rule["in"])
        for _, out, _, theme in self.each():
            full = []
            for l in theme["layers"]:
                if l["type"] == "image":
                    with Image.open(out / l["source"]) as img:
                        if img.size == (240, 240):
                            full.append(l)
            for day in (0, 1):
                for code in (0, 2, 3, 45, 61, 73, 95):
                    with self.subTest(variant=out.name, day=day, code=code):
                        values = {"wx.day": day, "wx.code": code, "time.hour": 12 if day else 23}
                        ids = [l["id"] for l in full if all(holds(r, values) for r in rules(l))]
                        self.assertEqual(len(ids), 1, ids)

    def test_rain_and_snow_stay_within_the_redraw_budget(self):
        """Above about 80,000 animated pixels a second the TV cannot keep up."""
        _, _, _, theme = next(self.each())
        by_id = {l["id"]: l for l in theme["layers"]}
        for falling in ("rain", "snow"):
            playing = [by_id[i] for i in (falling, "daytime", "foam")]
            self.assertLessEqual(sum(l["width"] * l["height"] * l["fps"] for l in playing), 80000, falling)

    def test_the_gull_roosts_at_night_and_in_bad_weather(self):
        for (edition, _, _), out, _, theme in self.each():
            with self.subTest(variant=out.name):
                gull = next((l for l in theme["layers"] if l["id"] == "gull"), None)
                self.assertEqual(gull is None, edition == "christmas", "it always snows at Christmas")
                if gull:
                    self.assertIn({"source": "wx.day", "in": [[1, 1]]}, rules(gull),
                                  "it does not fly when there is no feed to say it is day")
                    y = gull["bind"]["y"]
                    self.assertEqual((y["source"], y["input"]), ("wx.code", [2, 3]))
                    self.assertLessEqual(y["output"][1] + gull["height"], 0, "off-screen when overcast")

    def test_offline_icon(self):
        """Shows once two weather fetches in a row have been missed, not before the first one."""
        self.assertGreater(mt.STALE_MIN * 60, 2 * 900)
        for _, out, _, theme in self.each():
            with self.subTest(variant=out.name):
                self.assertEqual(theme["data"][0]["interval"], 900)
                icon = next(l for l in theme["layers"] if l["id"] == "offline")
                self.assertEqual(rules(icon), [{"source": "wx.age", "in": [[mt.STALE_MIN, None]]}])

    def test_the_foam_is_not_redrawn_with_the_castaway(self):
        for _, out, _, theme in self.each():
            with self.subTest(variant=out.name):
                by_id = {l["id"]: l for l in theme["layers"]}
                for who in ("daytime", "sleeper"):
                    self.assertLessEqual(by_id[who]["y"] + by_id[who]["height"], by_id["foam"]["y"])

    def test_the_fireworks_are_redrawn_alone(self):
        """Touching rectangles are redrawn as one, which slowed the TV to about a frame a second
        and lost the rockets' climb."""
        def box(l):
            return l["x"], l["y"], l["width"], l["height"]
        for edition in ("july4", "anniversary", "newyear"):
            for _, out, _, theme in ((k, o, w, t) for k, o, w, t in self.each() if k[0] == edition):
                with self.subTest(variant=out.name):
                    by_id = {l["id"]: l for l in theme["layers"]}
                    fw = by_id[edition + "-fireworks"]
                    x = fw["bind"]["x"]["output"][1] if "bind" in fw else fw["x"]
                    y, w, h = fw["y"], fw["width"], fw["height"]
                    for l in theme["layers"]:
                        if l["type"] == "animation" and l["id"] not in ("rain", "snow", "wind", "gull", fw["id"]):
                            lx, ly, lw, lh = box(l)
                            apart = lx >= x + w or lx + lw <= x or ly >= y + h or ly + lh <= y
                            self.assertTrue(apart, l["id"])
                    with Image.open(out / by_id["palm-night"]["source"]) as palm:
                        self.assertGreaterEqual(x, by_id["palm-night"]["x"] + palm.width, "clear of the palm")

    def test_fireworks_stay_within_the_redraw_budget(self):
        """Measured on an SDC2 TV: about 1.6 ms a row for every picture under a change, so some
        600 row-pictures a second; over that it drops frames."""
        for edition in ("july4", "anniversary", "newyear"):
            out = self.built[(edition, "c", 12)]
            boxes, load = {}, 0
            for l in json.loads((out / "theme.json").read_text())["layers"]:
                hidden = ("sky-day", "sky-overcast", "sky-night-fb", "sky-night-overcast", "palm-day", "palm-night-fb",
                          "cloud", "cloud-dark", "ship", "gull", "shark", "moon-fb", "morning", "daytime", "lunch",
                          "afternoon", "evening", "sleeper", "rain", "snow", "wind", "offline")
                if l["type"] in ("image", "animation") and l["id"] not in hidden:
                    if "width" in l:
                        size = (l["width"], l["height"])
                    else:
                        with Image.open(out / l["source"]) as img:
                            size = img.size
                    x = l["bind"]["x"]["output"][1] if l["x"] == -240 else l["x"]
                    playing = l["type"] == "animation" and ("frame" not in l.get("bind", {}) or
                                                            "group" in l["bind"]["frame"])
                    boxes[l["id"]] = (x, l["y"], *size, l["fps"] if playing and l["id"] != "moon" else 0)
            for (x, y, w, h, fps) in boxes.values():
                for row in range(y, y + h):
                    load += fps * sum(bx < x + w and x < bx + bw and by <= row < by + bh
                                      for (bx, by, bw, bh, _) in boxes.values())
            with self.subTest(edition=edition):
                self.assertLessEqual(load, 600)

    def test_the_everyday_theme_has_the_surprises(self):
        for (edition, _, _), out, _, theme in self.each():
            with self.subTest(variant=out.name):
                by_id = {l["id"]: l for l in theme["layers"]}
                for id_ in ("windy", "pirates", "whale"):
                    self.assertEqual(id_ in by_id, edition is None)
                if edition is None:
                    ship, pirates = by_id["ship"], by_id["pirates"]
                    self.assertEqual(ship["bind"], pirates["bind"], "they sail as one")
                    with Image.open(out / ship["source"]) as a, Image.open(out / pirates["source"]) as b:
                        alpha = b.getchannel("A").crop((0, ship["y"] - pirates["y"], a.width, b.height))
                        self.assertEqual(alpha.size, a.size)
                        for under, over in zip(a.getchannel("A").getdata(), alpha.getdata()):
                            self.assertTrue(over or not under, "the ship must not show behind the pirates")
                    self.assertGreaterEqual(by_id["whale"]["bind"]["x"]["output"][1],
                                            by_id["daytime"]["x"] + by_id["daytime"]["width"])

    def test_layer_order(self):
        """Sky under the island, the castaway over it, the text on top."""
        for _, out, _, theme in self.each():
            with self.subTest(variant=out.name):
                order = [l["id"] for l in theme["layers"]]
                pos = order.index
                self.assertLess(pos("sky-day"), pos("palm-day"))
                self.assertLess(pos("palm-day"), pos("morning"))
                self.assertLess(pos("snow"), pos("time-sh"))
                self.assertEqual(order[-2:], ["temp-sh", "temp"])


class Demo(unittest.TestCase):
    """--demo: every scene, by the second."""

    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            cls.theme = json.loads((mt.build(dest=tmp, demo=True) / "theme.json").read_text())

    def showing(self, minute, second):
        now = {"time.minute": minute, "time.second": second}
        return [l for l in self.theme["layers"] if all(
            r.get("missing", False) if minute is None else
            any(a <= now[r["source"]] % r.get("every", 3600) <= b for a, b in r["in"]) for r in rules(l))]

    def test_plays_every_activity(self):
        self.assertEqual(sorted(g for acts in mt.DEMO for g in acts), sorted(mt.ACTIVITIES))
        for acts in mt.DEMO:
            self.assertLessEqual(len(acts), MAX_FRAME_STOPS)
            self.assertEqual(len(acts) * mt.DEMO_SECONDS, 60)

    def test_one_sky_and_one_castaway_at_every_second(self):
        for minute, second in [(None, None)] + [(m, s) for m in (0, 1, 58, 59) for s in range(60)]:
            with self.subTest(minute=minute, second=second):
                ids = [l["id"] for l in self.showing(minute, second)]
                for kind in ("sky-", "palm-", "scenes-"):
                    self.assertEqual(len([i for i in ids if i.startswith(kind)]), 1, ids)
                night = minute is not None and minute % 2 == 1 and second >= mt.DEMO_NIGHT
                self.assertEqual("sky-night" in ids, night)
                self.assertEqual("palm-night" in ids, night)

    def test_needs_no_weather_and_installs_beside_the_real_theme(self):
        self.assertNotIn("data", self.theme)
        self.assertNotIn("wx.", json.dumps(self.theme))
        self.assertEqual(self.theme["theme"]["id"], "island-time-demo")
        ids = [l["id"] for l in self.theme["layers"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertLessEqual(len(ids), MAX_LAYERS)


class ForcedWeather(unittest.TestCase):
    """--force-weather test builds."""

    # The weather layers each one shows by day and by night, in the everyday theme.
    SHOWS = {
        "clear": {"gull", "sky-day", "sky-night", "moon"},
        "cloudy": {"gull", "sky-day", "sky-night", "moon", "cloud"},
        "overcast": {"sky-overcast", "sky-night-overcast", "cloud-dark"},
        "fog": {"sky-overcast", "sky-night-overcast", "cloud-dark"},
        "rain": {"sky-overcast", "sky-night-overcast", "cloud-dark", "rain"},
        "snow": {"sky-overcast", "sky-night-overcast", "cloud-dark", "snow"},
        "wind": {"gull", "sky-day", "sky-night", "moon", "cloud", "wind"},
        "storm": {"sky-overcast", "sky-night-overcast", "cloud-dark", "rain", "wind"},
        "blizzard": {"sky-overcast", "sky-night-overcast", "cloud-dark", "snow", "wind"},
    }

    def build(self, edition, weather):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            return json.loads((mt.build(edition, dest=tmp, weather=weather) / "theme.json").read_text())

    def test_shows_only_that_weather_without_the_feed(self):
        self.assertEqual(set(self.SHOWS), set(mt.FORCED_WEATHER))
        every = set().union(*self.SHOWS.values())
        for weather, expected in self.SHOWS.items():
            with self.subTest(weather=weather):
                theme = self.build(None, weather)
                by_id = {l["id"]: l for l in theme["layers"]}
                self.assertEqual(every & set(by_id), expected)
                self.assertFalse([i for i in by_id if i.endswith("-fb")])
                sources = {r["source"] for l in theme["layers"] for r in rules(l)}
                sources |= {b["source"] for l in theme["layers"] if l["id"] != "temp"
                            for b in l.get("bind", {}).values()}
                self.assertFalse([s for s in sources if s.startswith("wx.")])
                for name in ("rain", "snow", "wind"):
                    self.assertFalse(rules(by_id.get(name, {})), f"{name} always shows")
                self.assertEqual(rules(by_id["palm-night"]), [{"source": "time.hour", "in": [[0, 6], [19, 23]]}])
                self.assertEqual(rules(by_id["palm-day"]),
                                 [{"source": "time.hour", "in": [[7, 18]], "missing": True}])

    def test_installs_beside_the_real_theme(self):
        ids = {self.build(e, w)["theme"]["id"] for e in (None, "christmas") for w in ("rain", "snow")}
        self.assertEqual(len(ids), 4)
        self.assertFalse(ids & {v[0] for v in mt.EDITIONS.values()})
        longest = max((v[0] for v in mt.EDITIONS.values()), key=len) + "-test-" + max(mt.FORCED_WEATHER, key=len)
        self.assertTrue(ID_RE.match(longest), longest)


if __name__ == "__main__":
    unittest.main()
