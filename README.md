# Ski resort plugin for PhoneBox

[Français](README.fr.md)

Shows, on the [PhoneBox](https://github.com/ersinkoc/phonebox) panel, the data of a ski resort: its status (open,
partly open, closed), the snow depth **reported by the resort** at the base and the summit, open slopes and lifts, the
date of the last snowfall, the wind, and the weather of Saturday and Sunday. One card per resort: add two widgets to
show two resorts side by side.

![Two resorts side by side on a PhoneBox panel](docs/screenshot.png)

Tested with PhoneBox 0.11.6 and a macOS collector. The collector runs on macOS (it is installed as a `launchd` job);
the plugin itself works wherever PhoneBox runs.

Two parts:

- `collector/`: a Python script (standard library only) that reads the sources and pushes a `ski.<resort>` value to the
  PhoneBox agent. A PhoneBox plugin cannot make network requests itself.
- `plugin/ski/`: the PhoneBox plugin (API 1) that displays those values. It only reads `ski.*` values.

## Install

1. **Collector** (once, from `collector/`): `python3 ski_collector.py` to try it, then `./install.sh` to run it every
   hour (a `launchd` job of your account; log: `~/Library/Logs/phonebox-ski.log`; `./install.sh --remove` removes it).
2. **Plugin**: copy `plugin/ski/` to `~/Library/Application Support/PhoneBox/plugins/ski/` (or install the zip from the
   Releases page in *PhoneBox settings › General › Plugins*). Click **Rescan**, check what the plugin reads (`ski.`
   values), then enable it.
3. Add the **Ski resort** widget to a page, once per resort, and set its **key** (`sept-laux`, `alpe-d-huez`, ...).
   Default size: 6 columns out of 12, so two widgets fit side by side.

## Add a resort

Add an entry to `collector/stations.json`: `slug` (the pushed key, `ski.<slug>`), `name`, `skiradar` (the SkiRadar
id), `massif`, `lat`, `lon`, `baseM`, `summitM` (base and summit altitudes, in metres). List the ids with
`curl "https://api.skiradar.fr/api/v1/geo-feed?niche=montagne&massif=alpes-du-nord&limit=500"` (fields `id`, `massif`,
`geo`, `altitudes`). A resort with no `neige` block in that feed (about half of them) is shown as "Unknown" with the
"to check" badge: the feed has nothing reported for it.

## "To check" and the resort status

The figures are what the tourist office reports, relayed by SkiRadar with the time of the report. The card shows a
"to check" badge when that report is more than 48 hours old, or when it is missing while the resort is not closed.
There is no comparison with a model: a snow model knows neither groomed snow nor the wind, and it would wrongly flag
good measurements. The modelled value (Open-Meteo) stays on screen in small type, labelled "model", and is never mixed
with the reported one; when the report is missing in season, it is shown alone. Closed resort: "Closed", with no
misleading zeros. The wind shown is the model's, at the summit. The avalanche risk is not shown: the official
Météo-France bulletin needs an access key.

## Data and privacy

The collector calls `api.skiradar.fr` and `api.open-meteo.com` (the coordinates of your resorts go to Open-Meteo) and
pushes the result only to the PhoneBox agent on `127.0.0.1`. Nothing else leaves the computer. SkiRadar is a public
feed that may change; the reading code is isolated in `collector/sources.py`.

## Sources and attribution

- Snow, slopes, lifts, status and last snowfall: [skiradar.fr](https://skiradar.fr) (public
  [geo-feed](https://www.data.gouv.fr/dataservices/skiradar-feed-json-des-stations-de-ski-francaises)), which relays the
  figures reported by the resorts (ANMSM and official sites). One call per massif and per hour.
- Weekend weather, modelled snow and wind: [Open-Meteo](https://open-meteo.com) (CC BY 4.0).

## Tests

```
cd collector && python3 -m unittest discover -s tests -t .
cd plugin && node --test tests/*.test.js
```

## License

[MIT](LICENSE)
