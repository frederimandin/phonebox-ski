"""Builds the `v: 2` record pushed to PhoneBox. Pure functions: `now` and `today` are parameters."""
from datetime import date, datetime, timedelta, timezone

STALE_HOURS = 48
FUTURE_TOLERANCE_HOURS = 1
STATUS = {"ouvert": "open", "partiel": "partial", "ferme": "closed"}


def weekend_dates(today: date) -> tuple:
    """Saturday and Sunday of the current weekend, or of the next one."""
    weekday = today.weekday()  # Monday = 0 ... Sunday = 6
    if weekday == 6:
        saturday = today - timedelta(days=1)
    else:
        saturday = today + timedelta(days=5 - weekday)
    return saturday, saturday + timedelta(days=1)


def _nearest_hourly(meteo: dict, key: str, now: datetime):
    hourly = meteo.get("hourly") or {}
    times, values = hourly.get("time") or [], hourly.get(key) or []
    best, best_gap = None, None
    for stamp, value in zip(times, values):
        if value is None:
            continue
        gap = abs((datetime.fromisoformat(stamp) - now.replace(tzinfo=None)).total_seconds())
        if best_gap is None or gap < best_gap:
            best, best_gap = value, gap
    return best


def modelled_depth_cm(meteo: dict, now: datetime):
    depth = _nearest_hourly(meteo, "snow_depth", now)
    return None if depth is None else int(round(depth * 100))


def modelled_wind_kmh(meteo: dict, now: datetime):
    return _nearest_hourly(meteo, "wind_speed_10m", now)


def _daily_value(daily: dict, key: str, index):
    values = daily.get(key) or []
    if index is None or index >= len(values):
        return None
    return values[index]


def weekend_days(meteo: dict, today: date) -> list:
    daily = meteo.get("daily") or {}
    times = daily.get("time") or []
    days = []
    for day in weekend_dates(today):
        stamp = day.isoformat()
        index = times.index(stamp) if stamp in times else None
        days.append({
            "date": stamp,
            "weatherCode": _daily_value(daily, "weather_code", index),
            "tMinC": _daily_value(daily, "temperature_2m_min", index),
            "tMaxC": _daily_value(daily, "temperature_2m_max", index),
            "windMaxKmh": _daily_value(daily, "wind_speed_10m_max", index),
            "snowCm": _daily_value(daily, "snowfall_sum", index),
            "precipMm": _daily_value(daily, "precipitation_sum", index),
        })
    return days


def _parse_utc(text):
    if not isinstance(text, str):
        return None
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def is_stale(reported_at, now: datetime) -> bool:
    """True if the report is missing, unreadable, dated in the future or older than STALE_HOURS."""
    reported = _parse_utc(reported_at)
    if reported is None:
        return True
    age = now.astimezone(timezone.utc) - reported  # a naive `now` is taken as local time
    if age < -timedelta(hours=FUTURE_TOLERANCE_HOURS):
        return True
    return age > timedelta(hours=STALE_HOURS)


def _number(value):
    """Rounded int for a number, otherwise None (booleans and strings are not numbers)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return int(round(value))


def _text(value):
    return value if isinstance(value, str) else None


def _day(value):
    try:
        return date.fromisoformat(value).isoformat() if isinstance(value, str) else None
    except ValueError:
        return None


def _declared(neige) -> dict:
    neige = neige if isinstance(neige, dict) else {}
    reported = _text(neige.get("releveLe"))
    return {
        "status": STATUS.get(neige.get("statut"), "unknown"),
        "reportedAt": reported if _parse_utc(reported) else None,
        "baseCm": _number(neige.get("basCm")),
        "summitCm": _number(neige.get("hautCm")),
        "lastSnowfall": _day(neige.get("derniereChute")),
        "slopesOpen": _number(neige.get("pistesOuvertes")),
        "slopesTotal": _number(neige.get("pistesTotal")),
        "liftsOpen": _number(neige.get("remonteesOuvertes")),
        "liftsTotal": _number(neige.get("remonteesTotal")),
        "declarant": _text(neige.get("declarant")),
        "sourceUrl": _text(neige.get("sourceUrl")),
    }


def build_record(station: dict, skiradar_station: dict, meteo_base: dict, meteo_summit: dict, now: datetime) -> dict:
    declared = _declared(skiradar_station.get("neige"))
    no_measure = declared["baseCm"] is None and declared["summitCm"] is None
    return {
        "v": 2,
        "station": {"slug": station["slug"], "name": station["name"],
                    "baseM": station["baseM"], "summitM": station["summitM"]},
        "fetchedAt": now.replace(tzinfo=None).isoformat(timespec="seconds"),
        "declared": declared,
        "modelled": {
            "baseCm": modelled_depth_cm(meteo_base, now),
            "summitCm": modelled_depth_cm(meteo_summit, now),
            "windKmh": modelled_wind_kmh(meteo_summit, now),
        },
        "flags": {
            "stale": is_stale(declared["reportedAt"], now),
            "missing": declared["status"] != "closed" and no_measure,
        },
        "weekend": weekend_days(meteo_base, now.date()),
    }
