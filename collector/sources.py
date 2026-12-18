"""Data sources: SkiRadar (figures reported by the resorts) and Open-Meteo (weather, modelled snow)."""
import json
import urllib.error
import urllib.parse
import urllib.request

SKIRADAR_URL = "https://api.skiradar.fr/api/v1/geo-feed"
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
USER_AGENT = "phonebox-ski/0.2"


class SourceError(Exception):
    """A source did not answer, answered with an error, or returned something other than the expected JSON."""


def fetch_json(url: str, timeout: float = 20.0):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
    except urllib.error.HTTPError as error:
        error.close()
        raise SourceError("HTTP %d for %s" % (error.code, url)) from error
    except (urllib.error.URLError, OSError) as error:
        raise SourceError("unreachable: %s (%s)" % (url, error)) from error
    try:
        return json.loads(body)
    except ValueError as error:
        raise SourceError("non-JSON response for %s" % url) from error


def fetch_skiradar(massif: str, base_url: str = SKIRADAR_URL) -> list:
    query = urllib.parse.urlencode({"niche": "montagne", "massif": massif, "limit": 500})
    data = fetch_json("%s?%s" % (base_url, query))
    if not isinstance(data, dict) or not isinstance(data.get("stations"), list):
        raise SourceError("SkiRadar, massif %s: unexpected response" % massif)
    return data["stations"]


def find_station(stations: list, skiradar_id: str) -> dict:
    for station in stations:
        if isinstance(station, dict) and station.get("id") == skiradar_id:
            return station
    raise SourceError("SkiRadar: resort %s not in the feed" % skiradar_id)


def open_meteo_url(lat: float, lon: float, elevation_m: int) -> str:
    query = urllib.parse.urlencode({
        "latitude": lat,
        "longitude": lon,
        "elevation": elevation_m,
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,snowfall_sum,wind_speed_10m_max",
        "hourly": "snow_depth,wind_speed_10m",
        "timezone": "Europe/Paris",
        "past_days": 1,
        "forecast_days": 8,
    })
    return "%s?%s" % (OPEN_METEO_URL, query)


def fetch_open_meteo(lat: float, lon: float, elevation_m: int) -> dict:
    data = fetch_json(open_meteo_url(lat, lon, elevation_m))
    if not isinstance(data, dict) or data.get("error"):
        raise SourceError("Open-Meteo : %s" % (data.get("reason") if isinstance(data, dict) else "unexpected response"))
    return data
