import io
import json
import threading
import unittest
from contextlib import redirect_stderr
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import ski_collector
import sources

FIXTURES = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 12, 18, 12, 0)
STATIONS = [
    {"slug": "sept-laux", "name": "Les 7 Laux", "skiradar": "prapoutel", "massif": "alpes-du-nord",
     "lat": 45.25668, "lon": 5.99559, "baseM": 1350, "summitM": 2400},
    {"slug": "alpe-d-huez", "name": "Alpe d'Huez", "skiradar": "alpe-d-huez", "massif": "alpes-du-nord",
     "lat": 45.09, "lon": 6.07, "baseM": 1860, "summitM": 3330},
]
FEED = json.loads((FIXTURES / "skiradar_alpes_du_nord.json").read_text())["stations"]
METEO = json.loads((FIXTURES / "open_meteo_summit.json").read_text())


class FakePhoneBox:
    def __init__(self, status=200):
        self.received = []
        outer = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", 0))
                outer.received.append((self.path, self.headers.get("Content-Type"), self.rfile.read(length)))
                self.send_response(status)
                self.send_header("Content-Length", "2")
                self.end_headers()
                self.wfile.write(b"{}")

            def log_message(self, *args):
                pass

        self.httpd = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = "http://127.0.0.1:%d" % self.httpd.server_port

    def __enter__(self):
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *exc):
        self.httpd.shutdown()
        self.httpd.server_close()


class Feed:
    """Simulated SkiRadar feed: counts the calls."""
    def __init__(self, stations=FEED, error=None):
        self.stations, self.error, self.calls = stations, error, []

    def __call__(self, massif):
        self.calls.append(massif)
        if self.error:
            raise self.error
        return self.stations


def fake_meteo(lat, lon, elevation_m):
    return METEO


def paths(pb):
    return [p for p, _, _ in pb.received]


class PushTest(unittest.TestCase):
    def test_push_posts_json_with_ttl(self):
        rec = {"v": 2, "station": {"slug": "sept-laux"}}
        with FakePhoneBox() as pb:
            ski_collector.push("sept-laux", rec, base_url=pb.url)
        path, content_type, body = pb.received[0]
        self.assertEqual(path, "/api/push/ski.sept-laux?ttl=21600")
        self.assertEqual(content_type, "application/json")
        self.assertEqual(json.loads(body), rec)

    def test_push_raises_when_phonebox_refuses(self):
        with FakePhoneBox(status=500) as pb:
            with self.assertRaises(sources.SourceError):
                ski_collector.push("x", {"v": 2}, base_url=pb.url)

    def test_push_raises_when_phonebox_is_down(self):
        with self.assertRaises(sources.SourceError):
            ski_collector.push("x", {"v": 2}, base_url="http://127.0.0.1:9")


class RunOnceTest(unittest.TestCase):
    def run_once(self, pb, feed, stations=STATIONS, meteo=fake_meteo):
        err = io.StringIO()
        with redirect_stderr(err):
            failures = ski_collector.run_once(stations, NOW, pb.url, fetch_feed=feed, fetch_meteo=meteo)
        return failures, err.getvalue()

    def test_pushes_every_station_v2(self):
        with FakePhoneBox() as pb:
            failures, _ = self.run_once(pb, Feed())
        self.assertEqual(failures, 0)
        self.assertEqual(paths(pb), ["/api/push/ski.sept-laux?ttl=21600", "/api/push/ski.alpe-d-huez?ttl=21600"])
        sent = json.loads(pb.received[1][2])
        self.assertEqual(sent["v"], 2)
        self.assertEqual(sent["declared"]["summitCm"], 190)

    def test_one_feed_call_per_massif(self):
        feed = Feed()
        with FakePhoneBox() as pb:
            self.run_once(pb, feed)
        self.assertEqual(feed.calls, ["alpes-du-nord"])

    def test_feed_failure_fails_all_stations_of_massif(self):
        feed = Feed(error=sources.SourceError("SkiRadar down"))
        with FakePhoneBox() as pb:
            failures, err = self.run_once(pb, feed)
        self.assertEqual(failures, 2)
        self.assertEqual(pb.received, [])
        self.assertIn("sept-laux", err)
        self.assertIn("alpe-d-huez", err)
        self.assertEqual(feed.calls, ["alpes-du-nord"])

    def test_station_absent_from_feed_fails_only_that_one(self):
        feed = Feed(stations=[s for s in FEED if s["id"] == "alpe-d-huez"])
        with FakePhoneBox() as pb:
            failures, err = self.run_once(pb, feed)
        self.assertEqual(failures, 1)
        self.assertEqual(paths(pb), ["/api/push/ski.alpe-d-huez?ttl=21600"])
        self.assertIn("prapoutel", err)

    def test_meteo_failure_does_not_push_partial_record(self):
        def down(lat, lon, elevation_m):
            raise sources.SourceError("Open-Meteo down")

        with FakePhoneBox() as pb:
            failures, _ = self.run_once(pb, Feed(), meteo=down)
        self.assertEqual(failures, 2)
        self.assertEqual(pb.received, [])

    def test_unexpected_error_in_one_station_does_not_stop_others(self):
        broken = [{"id": "prapoutel", "neige": "not a dict"}] + [s for s in FEED if s["id"] == "alpe-d-huez"]
        with FakePhoneBox() as pb:
            failures, _ = self.run_once(pb, Feed(stations=broken))
        self.assertEqual(failures, 0)  # an unreadable snow block gives an "unknown" value, not a failure
        self.assertEqual(len(pb.received), 2)
        sent = json.loads(pb.received[0][2])
        self.assertEqual(sent["declared"]["status"], "unknown")

    def test_exception_inside_one_station_is_contained(self):
        calls = []

        def flaky(lat, lon, elevation_m):
            calls.append(1)
            if len(calls) == 1:
                raise RuntimeError("unexpected bug")
            return METEO

        with FakePhoneBox() as pb:
            failures, _ = self.run_once(pb, Feed(), meteo=flaky)
        self.assertEqual(failures, 1)
        self.assertEqual(paths(pb), ["/api/push/ski.alpe-d-huez?ttl=21600"])

    def test_two_massifs_two_feed_calls(self):
        other = dict(STATIONS[1], slug="autre", skiradar="autre", massif="pyrenees")
        feed = Feed()
        with FakePhoneBox() as pb:
            failures, _ = self.run_once(pb, feed, stations=[STATIONS[0], other])
        self.assertEqual(sorted(feed.calls), ["alpes-du-nord", "pyrenees"])
        self.assertEqual(failures, 1)  # "autre" does not exist in the test feed


class LoadStationsTest(unittest.TestCase):
    def test_default_stations_file(self):
        stations = ski_collector.load_stations(Path(ski_collector.__file__).parent / "stations.json")
        self.assertEqual([s["slug"] for s in stations], ["sept-laux", "alpe-d-huez"])
        laux, alpe = stations
        self.assertEqual((laux["name"], laux["skiradar"], laux["massif"], laux["lat"], laux["lon"], laux["baseM"], laux["summitM"]),
                         ("Les 7 Laux", "prapoutel", "alpes-du-nord", 45.25668, 5.99559, 1350, 2400))
        self.assertEqual((alpe["name"], alpe["skiradar"], alpe["massif"], alpe["lat"], alpe["lon"], alpe["baseM"], alpe["summitM"]),
                         ("Alpe d'Huez", "alpe-d-huez", "alpes-du-nord", 45.09, 6.07, 1860, 3330))

    def test_rejects_station_missing_a_key(self):
        path = Path(__file__).parent / "bad_stations.json"
        path.write_text(json.dumps([{"slug": "x", "name": "X"}]))
        try:
            with self.assertRaises(ValueError):
                ski_collector.load_stations(path)
        finally:
            path.unlink()


if __name__ == "__main__":
    unittest.main()
