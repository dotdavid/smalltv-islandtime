# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

"Island Time": a pixel-art castaway theme clock for the GeekMagic SmallTV running
[smalltv-mod](https://github.com/giovi321/smalltv-mod) (3.19.0+), plus holiday editions
(christmas, halloween, valentine, stpatricks, easter, lunar, july4, birthday, anniversary, newyear), each in four variants
(°C/°F × 12/24-hour). The whole project is one script, `make_theme.py` (Python 3 + Pillow),
which draws every image and writes `theme.json` (theme format spec 2). Unit tests are in
`tests/`; `stheme.py validate` is the authority on the format itself.

## Commands

`stheme.py` (packer, validator, preview renderer) is **not** in the repo. It comes from
smalltv-mod's [`smalltv-theme-clock` skill](https://github.com/giovi321/smalltv-mod/tree/main/skills/smalltv-theme-clock)
(`scripts/stheme.py`), whose `references/` and the
[theme format docs](https://giovi321.github.io/smalltv-mod/features/themes/) are the spec
for `theme.json`. CI downloads it to `tools/stheme.py` (gitignored), pinned by commit and SHA-256 in
`.github/workflows/build.yml`; fetch the same pinned copy locally with the `STHEME_URL` and
`STHEME_SHA256` from that file.

```sh
python3 make_theme.py                      # everyday theme, °C 12h -> sources/island-time/
python3 make_theme.py --edition christmas  # one edition -> sources/island-time-christmas/
python3 make_theme.py --units f --clock 24 # one variant -> sources/island-time-f-24h/
python3 make_theme.py --force-weather rain # test build that always rains -> sources/island-time-test-rain/
python3 make_theme.py --demo               # every scene in two minutes -> sources/island-time-demo/
python3 make_theme.py --all                # every edition × variant, and the demo (45 folders)

python3 -m unittest discover -s tests -v   # all tests (builds every variant into a temp dir, ~2 s)
python3 -m unittest tests.test_make_theme.BuiltThemes.test_units   # one test

python3 tools/stheme.py build sources/island-time island-time.stheme
python3 tools/stheme.py validate island-time.stheme
python3 tools/stheme.py preview island-time.stheme preview --time 2026-09-23T11:30:20 --seconds 6 \
  --data wx.temp=19 --data wx.code=1 --data wx.day=1
python3 tools/stheme.py install island-time.stheme --host <tv-ip> --password <pw> --activate [--replace]
```

`sources/`, `dist/`, `tools/` and `*.stheme` are build output and gitignored. The
`preview*.gif` files in the repo root are checked in and used by the README; regenerate
them with `stheme.py preview` (choose `--time`/`--data` to show the scene in question) when
the art changes.

## Release

CI (`.github/workflows/build.yml`) runs the `test` job, then the `build` job (build and
validate every variant) on each push and PR. Pushing a tag `vX.Y.Z` publishes a GitHub
Release, and the job fails unless the tag equals `VERSION` in `make_theme.py`, so bump
`VERSION` first. The release notes (in the workflow) and the README list the editions by
hand; update both, and add a `preview-<edition>.gif`, when adding one.

The firmware limits the tests enforce (40 layers, 36 show rules, 16 KiB manifest) are close:
New Year uses 39 layers and the everyday theme 35 of the 36 rules, so a
new timed layer has to be parked by a binding (`in_hours()`). The 24-hour variants have 2 fewer
layers (no AM/PM text and shadow). **A package holds 256 files and every animation frame is one**: Halloween
is at 255, so a new activity means dropping one, or frames elsewhere.

**Repaint cost is the real constraint on the device.** Each frame change of an animation
recomposites its whole rectangle through every layer under it, and the TV visibly draws a large
rectangle line by line (a 240×160 snow curtain looked like a 90s image download). Keep animations
small (`MAX_ANIMATION_AREA` in the tests, about a quarter of the screen) and don't stack
full-screen images that cover each other. `stheme.py preview` does not show this; only the TV
does. The cost is rows × pictures: the firmware makes three storage reads per row for every picture
under a change, even a covered or transparent one, and width matters little. So the island is part
of the sky pictures (only the palm top is a layer, for things that pass behind it), one sky is shown
at a time (offline at night is the exception: no show rules left), and boxes are kept short. Changed
rectangles that overlap are repainted as one, so the foam must not touch the castaway's box. Keep what plays together under about 80,000 pixels/s (width × height × fps).
Better: rows × pictures crossed × fps. Timed on the SDC2 TV (2026-12), a row costs about 1.6–2 ms per picture, so it
manages 500–600 row-pictures/s; over that it skips frames, and everything playing slows down together. That is why the
fireworks have the sky right of the palm to themselves and why he drops to `LATE_FPS` while they are on. To try a build on a TV: `stheme.py install … --replace --activate`. The TV refuses to
replace the theme it is showing, so activate another theme first.

## Architecture of make_theme.py

- **Pixel art** is drawn at half resolution (120×120 scene) and doubled with nearest-neighbour
  (`S = 2`, `up()`, `save()`). Sprites are ASCII grids whose characters index the palette `P`;
  `blit()` draws them. All geometry constants (`HORIZON`, `ISLAND_C`, `BOX`, …) are half-res;
  `scr()` converts to screen pixels for `theme.json`. Exception: the moon animation is saved at
  screen resolution (`double=False`).
- **Activities**: each `frames_*()` returns exactly `GROUP` (6) frames. `ACTIVITIES` maps the index
  constants `FISH, WALK, WAVE, …` to them, and they are concatenated in index order into one
  `castaway` animation (30 activities × 6 = 180 frames; the 256-file package is the limit). Five layers
  (morning/daytime/lunch/afternoon/evening) share that animation, each with a `show` rule on `time.hour` (all but
  daytime are parked off-screen by `parked_castaway()` instead, for no rule) and a
  `frame` binding on `time.minute` using `stops` with `group: GROUP`. Schedules are `MORNING`,
  `DAYTIME`, `LUNCH`, `AFTERNOON`, `EVENING` (max 16 stops each; each keeps the :30 ship/wave). Sleeping is a separate
  `sleep` animation. Adding an activity: new `frames_*()`, a new constant, an `ACTIVITIES` entry,
  and a place in a schedule.
- **Surprises** only in the everyday theme (`eggs` in `build()`), as the editions have no files to spare: on windy days
  (`WIND_KMH`) the `windy` layer replaces `daytime`, through `y` bindings on `wx.wind`, and plays `KITE_LOST` from
  `EXTRA_ACTIVITIES`; `pirates` sails exactly over the ship on 19 September; `whale` surfaces at 3:33 PM.
- **The raft** (`raft_frames()`, `RAFT_DAYS`): moored left of the island, it grows with the day of the month, by a
  `frame` binding on `time.day` without `group`, so it never plays and costs no repaints. The hammering
  activity shows only a plank, so it fits every stage.
- **Timed events without extra logic** (`when_overcast()` parks the gull and the dark cloud by
  weather code, through `y`, to save show rules): ship and gull move via `x` bound to `time.second` and
  appear via `show` on `time.minute`; the drifting clouds bind `x` to `time.minute`.
  `in_hours()` parks a layer off-screen through clamped `x`/`y` bindings on `time.hour`, saving show rules.
- **Weather** comes from Open-Meteo via the `wx` data source (`temp`, `wind`, `code`, `day`),
  using the device's location. It is fetched over plain `http`: the firmware gives a fetch 3 s in
  all, and `https` always failed on a TV (`fetchLast` in the TV's `/api/status` says how the last
  fetch went; previews never fetch). Weather-code ranges (`rain_codes`, `overcast_codes`, …) drive the
  sky/precipitation layers. Rain and snow fill only the sky band (`PRECIP_Y`, `PRECIP_H`), a
  little past the horizon, and `fade_out()` fades their bottom rows; their frame counts divide
  `PRECIP_H` so they loop seamlessly. Wind gusts (`wind_frames()`, `WIND_Y`/`WIND_H`) show above
  `WIND_KMH`; wind stays in km/h in every variant since it is never displayed. Every day/night layer has a `-fb` twin keyed on `time.hour` that only
  shows when `wx.day` is missing, so the theme looks right offline. The daytime castaway layer
  has `missing: True` so something shows before the clock is set.
- **Offline icon** (`offline_icon()`, `STALE_MIN`): themes cannot read the Wi-Fi state, so it goes by
  `wx.age` (minutes since the last good fetch), in a show rule: the firmware takes `.age` in bindings too, but
  `stheme.py` refuses it there. Forced-weather builds leave it out.
- **Layer order is draw order** in the `layers` list (sky → celestial → ship/gull → island →
  edition overlay → raft → shark → castaway → rain/snow/wind → text). Text layers come in pairs with a
  `-sh` drop shadow via `text()`.
- **Editions** are entries in `EDITIONS` (theme id, name, hat colour, band colour; `None` is the
  base theme) plus `EDITION_ART` (overlay frames function and fps). Overlay functions draw
  full-scene 120×120 half-res frames; `split_overlay()` turns them into a still image,
  painted into the sky and palm pictures, plus small animations of only the changing bands (`<edition>`,
  `<edition>-2`, …). They are drawn under the castaway and are not darkened at night. `build()`
  swaps `P["Y"]`/`P["y"]` for the hat and has a few `if edition == ...` branches (Christmas uses
  the overcast sky as its only day sky and snows always; July 4th, Anniversary and New Year add an
  evening fireworks layer, cropped to the sky the bursts use; at New Year he stays up until 1 AM, on the `PARTY` schedule. From 8 PM
  those three show him in the `late` layer, at `LATE_FPS`). Each edition has its
  own theme id so they install side by side. Keep overlay art clear of where he stands and of
  the campfire (`FIRE_X`) and fishing line on the right of the island.
- **Variants** (`build(edition, units, clock, dest)`, `UNITS`, `CLOCKS`, `variant_name()`): the
  firmware exposes no unit or 12/24h setting to themes, so each combination is its own package
  in `sources/<id>[-f][-24h]/`. Variants keep the edition's theme id (installing one replaces
  another) and get a name suffix like `(F, 24h)`. °F adds `&temperature_unit=fahrenheit` to the
  Open-Meteo URL and uses °F colour stops; 24h uses `{HH}` and drops the AM/PM layers.
- **The demo** (`--demo`, `DEMO`, `demo_layers()`): the everyday theme with every activity and raft stage on
  `time.second`, a night sky for the evening ones, and no data source. It is released, in one variant only. A new
  activity needs a place in `DEMO` too.
- **Forced-weather test builds** (`--force-weather`, `FORCED_WEATHER`, `force_weather()`): for
  trying weather on a TV without waiting for it. The `wx.code`/`wx.wind` rules are resolved at
  build time and `wx.day` becomes the clock, so they need no weather feed. They get their own
  theme id (`…-test-rain`), work with any edition or variant, and are never part of `--all`.
- `theme.json` is written one layer per line on purpose: it must stay under the firmware's
  16 KiB limit, which fully indented JSON would exceed.
