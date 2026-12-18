<h1 align="center">Island Time</h1>

<p align="center">
  A castaway clock theme for the <b>GeekMagic SmallTV</b> (and its clones) running
  <a href="https://github.com/giovi321/smalltv-mod">smalltv-mod</a>.<br/>
  No home server needed: the time comes from the TV itself, and the weather from
  <a href="https://open-meteo.com">Open-Meteo</a> (free, no account, no API key).
</p>

---

## The theme

<table>
<tr>
<td width="50%" valign="top">
<img src="preview.gif" alt="Island Time: a castaway waving at a passing ship" width="100%"/>
</td>
<td width="50%" valign="top">

### Island Time
[`island-time.stheme`](island-time.stheme) · 52 KB

A castaway on a tiny island, getting through his day:

- **Fishing** most of the time, with the odd bite
- **Pacing** the island at :10, :28 and :42
- **Shaking the palm** at :20 and :50, until a coconut lands on his head
- **Half past every hour** a ship sails along the horizon. He jumps and waves. It doesn't stop.
- **A seagull** flies over every five minutes
- **From 10 PM to 7 AM** he sleeps under his hat

The sky changes at the real sunset, the moon shows the real phase, and the weather
is live: grey skies and a cloud bank when it's overcast, rain or snow falling from it,
and a white cloud drifting by on a partly cloudy day. 12-hour time with AM/PM, the date and the
temperature.

</td>
</tr>
<tr>
<td><img src="preview-coconut.gif" alt="The coconut gag" width="100%"/><br/><sub>:20 and :50, coconut o'clock</sub></td>
<td><img src="preview-night.gif" alt="Night: asleep under the moon" width="100%"/><br/><sub>Night: the moon phase is computed on the TV</sub></td>
</tr>
<tr>
<td><img src="preview-rain.gif" alt="Rain" width="100%"/><br/><sub>Rain: grey skies, a cloud bank and a greyer sea</sub></td>
<td></td>
</tr>
</table>

---

## Install

You need **smalltv-mod 3.18.0 or later**. Island Time picks up the TV's own location
for the weather, which needs a release after 3.17.0.

1. Download the `.stheme` file (open it on GitHub and press **Download raw file**)
2. In the TV's web UI, open **Display → Theme clocks → Install .stheme** and choose the file
3. Press **Use theme**
4. Under **Clock & night mode**, set your **timezone** and **location**
5. Back in **Theme clocks**, tick the switch next to the theme that says it
   **sends the device location to api.open-meteo.com**. Until you tick it the
   weather shows `--C`, and the clock alone decides day and night (dark from 7 PM
   to 7 AM).

Or install from a shell on the same network, using the theme skill's script (see below):

```sh
python3 stheme.py install island-time.stheme --host <tv-ip> --password <web-password> --activate
```

## Privacy

The theme sends the TV's location, rounded to 2 decimal places (about 1 km), to
`api.open-meteo.com` every 15 minutes to fetch the temperature, the weather code and
whether it is day. It sends nothing until you allow it per theme (step 5 above).

## Rebuild or remix

Every picture is drawn by a single Python script with Pillow, so you can change the
art, the colours or his schedule and rebuild:

```sh
python3 make_theme.py                              # writes source/ (theme.json + PNGs)
python3 stheme.py build source island-time.stheme  # pack it
python3 stheme.py preview island-time.stheme preview --time 2026-09-23T11:30:20 --seconds 6 \
  --data wx.temp=19 --data wx.code=1 --data wx.day=1
```

`stheme.py` is the packer, validator and preview renderer from
smalltv-mod's
[`smalltv-theme-clock` skill](https://github.com/giovi321/smalltv-mod/tree/main/skills/smalltv-theme-clock).
smalltv-mod's own `tools/smalltv_theme.py build` packs `source/` byte for byte the same.

Ideas that fit the format: more activities in the `castaway` frame groups, a
schedule change in `minute_stops`, or a rescue boat on a particular date (`time.month` and
`time.day` in a `show` rule).

## How it's built

- **Pixel art** is drawn at 120×120 and doubled, then packed as spec 2 STI2 images.
  With few colours and lots of transparency, the whole theme is 52 KB.
- **His day** is one 32-frame animation in four groups of 8 frames (fishing, pacing,
  waving, coconut). A `frame` binding on `time.minute` picks the group to play.
- **The ship and the gull** have their `x` bound to `time.second`, and `show` rules on
  `time.minute` decide when they appear.
- **Day and night** come from Open-Meteo's `is_day`. A second set of night layers shows
  only while there is no weather data, keyed on `time.hour`, so the theme still looks
  right offline.
- **The moon** uses the firmware's built-in `time.moon` (age of the moon in days), so it
  needs no network.

## Credits

- [smalltv-mod](https://github.com/giovi321/smalltv-mod) by giovi321: the firmware, the
  theme format and the theme skill
- Weather data by [Open-Meteo](https://open-meteo.com) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/))
- Inspired by the cartoon desert island, and by the screensavers that kept a little guy
  busy on one in the '90s. Everything here is original art.

## License

[MIT](LICENSE)
