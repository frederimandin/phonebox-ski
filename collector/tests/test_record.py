import copy
import json
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import record

FIXTURES = Path(__file__).parent / "fixtures"


def load(name):
    return json.loads((FIXTURES / name).read_text())


FEED = load("skiradar_alpes_du_nord.json")["stations"]
ALPE_SR = next(s for s in FEED if s["id"] == "alpe-d-huez")
PRAPOUTEL_SR = next(s for s in FEED if s["id"] == "prapoutel")
METEO = load("open_meteo_summit.json")

SEPT_LAUX = {"slug": "sept-laux", "name": "Les 7 Laux", "baseM": 1350, "summitM": 2400}
ALPE = {"slug": "alpe-d-huez", "name": "Alpe d'Huez", "baseM": 1860, "summitM": 3330}
NOW = datetime(2026, 12, 18, 12, 0)
UTC_NOW = datetime(2026, 12, 18, 12, 0, tzinfo=timezone.utc)


def with_neige(station, **changes):
    s = copy.deepcopy(station)
    s["neige"] = {**(s.get("neige") or {}), **changes}
    return s


def build(station, sr, now=NOW):
    return record.build_record(station, sr, METEO, METEO, now)


class WeekendDatesTest(unittest.TestCase):
    def test_saturday_sunday_monday(self):
        self.assertEqual(record.weekend_dates(date(2026, 12, 19)), (date(2026, 12, 19), date(2026, 12, 20)))
        self.assertEqual(record.weekend_dates(date(2026, 12, 20)), (date(2026, 12, 19), date(2026, 12, 20)))
        self.assertEqual(record.weekend_dates(date(2026, 12, 21)), (date(2026, 12, 26), date(2026, 12, 27)))

    def test_friday_gives_next_weekend(self):
        self.assertEqual(record.weekend_dates(date(2026, 12, 18)), (date(2026, 12, 19), date(2026, 12, 20)))


class IsStaleTest(unittest.TestCase):
    def reported(self, delta):
        return (UTC_NOW + delta).strftime("%Y-%m-%dT%H:%M:%S.000Z")

    def test_boundaries(self):
        self.assertFalse(record.is_stale(self.reported(-timedelta(hours=47)), UTC_NOW))
        self.assertTrue(record.is_stale(self.reported(-timedelta(hours=49)), UTC_NOW))

    def test_missing_or_unreadable_is_stale(self):
        self.assertTrue(record.is_stale(None, UTC_NOW))
        self.assertTrue(record.is_stale("not a date", UTC_NOW))

    def test_future_dates(self):
        self.assertTrue(record.is_stale(self.reported(timedelta(hours=3)), UTC_NOW))
        self.assertFalse(record.is_stale(self.reported(timedelta(minutes=10)), UTC_NOW))


class MeteoTest(unittest.TestCase):
    def test_modelled_depth_converts_metres_to_cm(self):
        meteo = {"hourly": {"time": ["2026-12-18T11:00", "2026-12-18T12:00", "2026-12-18T13:00"],
                            "snow_depth": [0.10, 0.234, 0.30]}}
        self.assertEqual(record.modelled_depth_cm(meteo, NOW), 23)

    def test_modelled_depth_none_when_missing(self):
        meteo = {"hourly": {"time": ["2026-12-18T12:00"], "snow_depth": [None]}}
        self.assertIsNone(record.modelled_depth_cm(meteo, NOW))

    def test_modelled_wind_nearest_hour(self):
        meteo = {"hourly": {"time": ["2026-12-18T11:00", "2026-12-18T12:00", "2026-12-18T13:00"],
                            "wind_speed_10m": [10.0, 37.9, 50.0]}}
        self.assertEqual(record.modelled_wind_kmh(meteo, NOW), 37.9)

    def test_modelled_wind_none_when_missing(self):
        self.assertIsNone(record.modelled_wind_kmh({"hourly": {"time": [], "wind_speed_10m": []}}, NOW))
        self.assertIsNone(record.modelled_wind_kmh({}, NOW))

    def test_weekend_days_from_fixture(self):
        days = record.weekend_days(METEO, date(2026, 12, 18))
        self.assertEqual([d["date"] for d in days], ["2026-12-19", "2026-12-20"])
        self.assertEqual(set(days[0]), {"date", "weatherCode", "tMinC", "tMaxC", "windMaxKmh", "snowCm", "precipMm"})

    def test_weekend_days_tolerates_nulls(self):
        meteo = {"daily": {"time": ["2026-12-19", "2026-12-20"], "weather_code": [None, 3],
                           "temperature_2m_min": [None, -1.0], "temperature_2m_max": [None, 2.0],
                           "wind_speed_10m_max": [None, 10.0], "snowfall_sum": [None, 0.5],
                           "precipitation_sum": [None, 1.2]}}
        days = record.weekend_days(meteo, date(2026, 12, 18))
        self.assertIsNone(days[0]["weatherCode"])
        self.assertIsNone(days[0]["tMinC"])
        self.assertEqual(days[1]["weatherCode"], 3)

    def test_weekend_days_missing_date_gives_empty_day(self):
        meteo = {"daily": {"time": ["2026-12-19"], "weather_code": [3], "temperature_2m_min": [0],
                           "temperature_2m_max": [1], "wind_speed_10m_max": [5], "snowfall_sum": [0],
                           "precipitation_sum": [0]}}
        days = record.weekend_days(meteo, date(2026, 12, 18))
        self.assertEqual(len(days), 2)
        self.assertEqual(days[1]["date"], "2026-12-20")
        self.assertIsNone(days[1]["weatherCode"])


class BuildRecordTest(unittest.TestCase):
    def test_alpe_partial_with_real_values(self):
        rec = build(ALPE, ALPE_SR)
        d = rec["declared"]
        self.assertEqual(rec["v"], 2)
        self.assertEqual(rec["station"], {"slug": "alpe-d-huez", "name": "Alpe d'Huez", "baseM": 1860, "summitM": 3330})
        self.assertEqual(d["status"], "partial")
        self.assertEqual((d["baseCm"], d["summitCm"]), (53, 190))
        self.assertEqual((d["slopesOpen"], d["slopesTotal"]), (70, 112))
        self.assertEqual((d["liftsOpen"], d["liftsTotal"]), (51, 68))
        self.assertEqual(d["lastSnowfall"], "2026-11-25")
        self.assertEqual(d["reportedAt"], "2026-12-18T10:00:33.000Z")
        self.assertEqual(rec["flags"], {"stale": False, "missing": False})
        self.assertEqual(len(rec["weekend"]), 2)
        self.assertEqual(rec["modelled"]["windKmh"], 37.9)
        json.dumps(rec)

    def test_sept_laux_closed_fresh(self):
        rec = build(SEPT_LAUX, PRAPOUTEL_SR)
        d = rec["declared"]
        self.assertEqual(d["status"], "closed")
        self.assertIsNone(d["baseCm"])
        self.assertIsNone(d["summitCm"])
        self.assertEqual((d["slopesOpen"], d["slopesTotal"], d["liftsOpen"], d["liftsTotal"]), (0, 51, 0, 22))
        self.assertEqual(rec["flags"], {"stale": False, "missing": False})

    def test_closed_but_old_report_is_stale(self):
        rec = build(SEPT_LAUX, PRAPOUTEL_SR, now=datetime(2026, 12, 21, 12, 0))
        self.assertTrue(rec["flags"]["stale"])
        self.assertFalse(rec["flags"]["missing"])

    def test_missing_neige_block_is_unknown_and_missing(self):
        sr = copy.deepcopy(ALPE_SR)
        del sr["neige"]
        rec = build(ALPE, sr)
        d = rec["declared"]
        self.assertEqual(d["status"], "unknown")
        self.assertTrue(rec["flags"]["missing"])
        self.assertTrue(rec["flags"]["stale"])
        for key in ("reportedAt", "baseCm", "summitCm", "lastSnowfall", "slopesOpen", "slopesTotal", "liftsOpen", "liftsTotal"):
            self.assertIsNone(d[key], key)

    def test_neige_none_is_like_missing(self):
        sr = copy.deepcopy(ALPE_SR)
        sr["neige"] = None
        self.assertEqual(build(ALPE, sr)["declared"]["status"], "unknown")

    def test_unknown_status_value_maps_to_unknown(self):
        self.assertEqual(build(ALPE, with_neige(ALPE_SR, statut="bizarre"))["declared"]["status"], "unknown")
        self.assertEqual(build(ALPE, with_neige(ALPE_SR, statut="inconnu"))["declared"]["status"], "unknown")

    def test_open_status_maps(self):
        self.assertEqual(build(ALPE, with_neige(ALPE_SR, statut="ouvert"))["declared"]["status"], "open")

    def test_open_without_numbers_is_missing(self):
        sr = with_neige(ALPE_SR, statut="ouvert", basCm=None, hautCm=None)
        self.assertTrue(build(ALPE, sr)["flags"]["missing"])

    def test_one_measure_present_is_not_missing(self):
        sr = with_neige(ALPE_SR, basCm=None)
        self.assertFalse(build(ALPE, sr)["flags"]["missing"])

    def test_weird_value_types_do_not_raise(self):
        sr = with_neige(ALPE_SR, basCm="beaucoup", pistesOuvertes=[], derniereChute=12)
        rec = build(ALPE, sr)
        self.assertIsNone(rec["declared"]["baseCm"])
        self.assertIsNone(rec["declared"]["slopesOpen"])
        self.assertIsNone(rec["declared"]["lastSnowfall"])
        json.dumps(rec)


if __name__ == "__main__":
    unittest.main()
