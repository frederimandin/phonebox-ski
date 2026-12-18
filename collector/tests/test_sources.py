import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import sources

FIXTURES = Path(__file__).parent / "fixtures"


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.paths.append(self.path)
        status, body = self.server.reply
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


class _Server:
    def __init__(self, status, body):
        self.httpd = HTTPServer(("127.0.0.1", 0), _Handler)
        self.httpd.reply = (status, body)
        self.httpd.paths = []
        self.url = "http://127.0.0.1:%d" % self.httpd.server_port

    @property
    def paths(self):
        return self.httpd.paths

    def __enter__(self):
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *exc):
        self.httpd.shutdown()
        self.httpd.server_close()


def feed_text():
    return (FIXTURES / "skiradar_alpes_du_nord.json").read_text()


class FetchJsonTest(unittest.TestCase):
    def test_raises_on_invalid_json(self):
        with _Server(200, "<html>not json</html>") as s:
            with self.assertRaises(sources.SourceError):
                sources.fetch_json(s.url + "/x")

    def test_raises_on_http_500(self):
        with _Server(500, '{"error":"boom"}') as s:
            with self.assertRaises(sources.SourceError):
                sources.fetch_json(s.url + "/x")

    def test_raises_when_unreachable(self):
        with self.assertRaises(sources.SourceError):
            sources.fetch_json("http://127.0.0.1:9/x", timeout=1.0)


class SkiradarTest(unittest.TestCase):
    def test_fetch_skiradar_returns_stations(self):
        with _Server(200, feed_text()) as s:
            stations = sources.fetch_skiradar("alpes-du-nord", base_url=s.url)
        self.assertEqual({st["id"] for st in stations}, {"prapoutel", "alpe-d-huez"})
        self.assertIn("niche=montagne", s.paths[0])
        self.assertIn("massif=alpes-du-nord", s.paths[0])
        self.assertIn("limit=500", s.paths[0])

    def test_fetch_skiradar_raises_on_missing_stations_key(self):
        with _Server(200, '{"error":"x"}') as s:
            with self.assertRaises(sources.SourceError):
                sources.fetch_skiradar("alpes-du-nord", base_url=s.url)

    def test_fetch_skiradar_raises_on_http_503(self):
        with _Server(503, '{"error":"incident"}') as s:
            with self.assertRaises(sources.SourceError):
                sources.fetch_skiradar("alpes-du-nord", base_url=s.url)

    def test_find_station_returns_entry(self):
        stations = json.loads(feed_text())["stations"]
        self.assertEqual(sources.find_station(stations, "prapoutel")["name"], "Prapoutel")

    def test_find_station_raises_when_absent(self):
        stations = json.loads(feed_text())["stations"]
        with self.assertRaises(sources.SourceError):
            sources.find_station(stations, "nulle-part")


class OpenMeteoTest(unittest.TestCase):
    def test_url_requests_snow_depth_and_wind(self):
        url = sources.open_meteo_url(45.25668, 5.99559, 2400)
        self.assertIn("snow_depth", url)
        self.assertIn("wind_speed_10m", url)
        self.assertIn("elevation=2400", url)

    def test_fixture_has_expected_shape(self):
        m = json.loads((FIXTURES / "open_meteo_summit.json").read_text())
        self.assertIn("daily", m)
        self.assertIn("snow_depth", m["hourly"])
        self.assertIn("wind_speed_10m", m["hourly"])


if __name__ == "__main__":
    unittest.main()
