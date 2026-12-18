#!/usr/bin/env python3
"""Ski collector for PhoneBox: reads SkiRadar (figures reported by the resorts) and Open-Meteo, and pushes a `ski.<resort>` value to the agent."""
import json
import sys
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

import record
import sources

PHONEBOX_URL = "http://127.0.0.1:8765"
TTL_SECONDS = 6 * 3600
STATION_KEYS = ("slug", "name", "skiradar", "massif", "lat", "lon", "baseM", "summitM")


def load_stations(path: Path) -> list:
    stations = json.loads(Path(path).read_text(encoding="utf-8"))
    for station in stations:
        missing = [key for key in STATION_KEYS if key not in station]
        if missing:
            raise ValueError("station %r: missing keys %s" % (station.get("slug"), ", ".join(missing)))
    return stations


def push(slug: str, rec: dict, base_url: str = PHONEBOX_URL, ttl: int = TTL_SECONDS) -> None:
    url = "%s/api/push/ski.%s?ttl=%d" % (base_url, slug, ttl)
    request = urllib.request.Request(
        url, data=json.dumps(rec).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json", "User-Agent": sources.USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            response.read()
    except urllib.error.HTTPError as error:
        error.close()
        raise sources.SourceError("PhoneBox refused the value ski.%s (HTTP %d)" % (slug, error.code)) from error
    except (urllib.error.URLError, OSError) as error:
        raise sources.SourceError("PhoneBox unreachable at %s (%s)" % (base_url, error)) from error


def run_once(stations: list, now: datetime, base_url: str = PHONEBOX_URL,
             fetch_feed=sources.fetch_skiradar, fetch_meteo=sources.fetch_open_meteo) -> int:
    """One SkiRadar call per massif; each resort is handled separately. Returns the number of failed resorts."""
    failures = 0
    feeds = {}  # massif -> list of resorts, or the error met (a single call per massif and per run)

    def report(station, error):
        print("%s: %s: %s" % (now.isoformat(timespec="seconds"), station.get("slug"), error), file=sys.stderr)

    for station in stations:
        try:
            massif = station["massif"]
            if massif not in feeds:
                try:
                    feeds[massif] = fetch_feed(massif)
                except Exception as error:
                    feeds[massif] = error
            feed = feeds[massif]
            if isinstance(feed, Exception):
                raise feed
            skiradar = sources.find_station(feed, station["skiradar"])
            meteo_base = fetch_meteo(station["lat"], station["lon"], station["baseM"])
            meteo_summit = fetch_meteo(station["lat"], station["lon"], station["summitM"])
            rec = record.build_record(station, skiradar, meteo_base, meteo_summit, now)
            push(station["slug"], rec, base_url=base_url)
        except Exception as error:  # one failing resort must not stop the others
            failures += 1
            report(station, error)
    return failures


def main() -> int:
    stations = load_stations(Path(__file__).parent / "stations.json")
    return run_once(stations, datetime.now())


if __name__ == "__main__":
    sys.exit(main())
