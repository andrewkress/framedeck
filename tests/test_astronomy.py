from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zoneinfo import ZoneInfo

from PIL import Image, ImageChops
import yaml

from framedeck.config import load
from framedeck.plugins.astronomy import latest_kp, daylight_label
from framedeck.plugins.ephemeris import daylight, lunar_phase
from framedeck.runtime.engine import Engine

ROOT = Path(__file__).resolve().parents[1]
CHICAGO = ZoneInfo("America/Chicago")
SOURCE = "planetary_kp"


class SkyTests(unittest.TestCase):
    def test_spring_transition(self):
        # Published Chicago local times, see docs/testing.md.
        for day, rise, setting in [(7, 375, 1067), (8, 433, 1129)]:
            start, end, duration = daylight(
                date(2026, 3, day), CHICAGO, 41.8781, -87.6298
            )
            for instant, expected in [(start, rise), (end, setting)]:
                self.assertAlmostEqual(
                    instant.hour * 60 + instant.minute + instant.second / 60,
                    expected,
                    delta=2,
                )
            self.assertAlmostEqual(duration, setting - rise, delta=2)

    def test_polar(self):
        zone = ZoneInfo("Europe/Oslo")
        for month, minutes, label in [(6, 1440, "Polar day"), (12, 0, "Polar night")]:
            events = daylight(date(2026, month, 21), zone, 69.6492, 18.9553)
            self.assertEqual(events, (None, None, minutes))
            self.assertEqual(daylight_label(*events), label)

    def test_primary_phases(self):
        # US Naval Observatory, December 2026, UTC.
        for day, phase, lit in [
            ("09T00:52", "New moon", 0),
            ("17T05:42", "First quarter", 0.5),
            ("24T01:28", "Full moon", 1),
            ("30T18:59", "Last quarter", 0.5),
        ]:
            _, fraction, label = lunar_phase(
                datetime.fromisoformat("2026-12-" + day + "Z")
            )
            self.assertEqual(phase, label)
            self.assertAlmostEqual(fraction, lit, delta=0.02)

    def test_date_and_location_cache(self):
        day = date(2026, 3, 7)
        original = daylight(day, CHICAGO, 41.8781, -87.6298)
        tomorrow = daylight(day + timedelta(days=1), CHICAGO, 41.8781, -87.6298)
        other = daylight(day, CHICAGO, 32.78, -96.80)
        self.assertEqual(tomorrow[0].day, 8)
        self.assertNotEqual(original[0].time(), tomorrow[0].time())
        self.assertNotEqual(original[0], other[0])

    def test_latest_valid_kp(self):
        now = datetime.fromisoformat("2026-12-18T20:00:00Z")
        rows = [
            {"time_tag": "2026-12-18T19:57:00", "estimated_kp": 0},
            {"time_tag": "2026-12-18T19:50:00Z", "estimated_kp": 4.33},
            {"time_tag": "2026-12-18T19:59:00", "estimated_kp": 10},
            {"time_tag": "2026-12-19T20:00:00", "estimated_kp": 3},
        ]
        self.assertEqual(
            latest_kp(rows, now), {"value": 0, "as_of": now.timestamp() - 180}
        )
        with self.assertRaises(ValueError):
            latest_kp(rows[2:], now)


class AstronomyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "config.yaml"
        self.raw = yaml.safe_load((ROOT / "config/framedeck.example.yaml").read_text())
        self.raw["cache_dir"] = tmp.name
        self.raw["slides"] = [
            s for s in self.raw["slides"] if s["id"] == "astronomy.sky"
        ]
        self.options = self.raw["plugins"]["astronomy"]
        self.options["enabled"] = True

    def engine(self, demo=False):
        self.path.write_text(yaml.safe_dump(self.raw))
        engine = Engine(load(self.path), demo)
        self.addCleanup(engine.close)
        return engine

    @patch("requests.Session.get", side_effect=AssertionError)
    def test_demo_and_outage(self, get):
        e = self.engine(True)
        now = e.wall(e.start)
        sample = e.samples[SOURCE]
        sky = e.plugins["astronomy"]
        _, image = e.render("astronomy.sky", [sample], False, now)
        with Image.open(ROOT / "tests/golden/astronomy.png") as ref:
            self.assertIsNone(ImageChops.difference(image, ref).getbbox())
        self.assertEqual(sky.kp_label(sample.payload, now)[0], "Kp 2.67")
        self.assertEqual(
            sky.kp_label(sample.payload, now + timedelta(minutes=13))[0], "Stale"
        )
        for samples in ([sample], []):
            _, offline = e.render("astronomy.sky", samples, True, now)
            self.assertIsNone(
                ImageChops.difference(image, offline).crop((0, 0, 480, 270)).getbbox()
            )
        get.assert_not_called()
        self.assertFalse(e.caches["astronomy"].path.exists())

    def test_noaa_disabled(self):
        self.options["space_weather"]["enabled"] = False
        self.options.update(latitude=-33.86, longitude=151.2, location_name="Sydney")
        del self.raw["plugins"]["weather"]
        self.raw["timezone"] = "Australia/Sydney"
        with patch("framedeck.registry.SpaceWeather") as provider:
            e = self.engine()
            self.assertFalse(e.providers)
            self.assertFalse(e.period)
            self.assertEqual(
                e.render("astronomy.sky", [], False, e.wall(e.start))[1].size,
                (480, 320),
            )
            provider.assert_not_called()

    def test_switches(self):
        self.raw["slides"].append(
            dict(id="clock.local", duration_seconds=12, refresh_seconds=60)
        )
        for plugin, slide in [(True, False), (False, True)]:
            self.options["enabled"] = plugin
            self.raw["slides"][0]["enabled"] = slide
            e = self.engine()
            self.assertNotIn("astronomy", e.plugins)
            self.assertEqual(list(e.views), ["clock.local"])

    def test_config(self):
        for options in [
            dict(latitude=42),
            dict(latitude=92, longitude=45),
            dict(space_weather={"enabled": "no"}),
            dict(space_weather={"max_age_minutes": 0}),
        ]:
            self.options.update(options)
            with self.assertRaises(ValueError):
                self.engine()
            for key in options:
                self.options.pop(key)

    def test_cache_recovery(self):
        e = self.engine()
        now = datetime.now(timezone.utc)

        def reading(minutes):
            return [
                {
                    "time_tag": (now - timedelta(minutes=minutes)).isoformat(),
                    "estimated_kp": 1.67,
                }
            ]

        client = e.providers["astronomy"].client
        with patch.object(client, "get", side_effect=[reading(2), reading(10), []]):
            sample = e.fetch("astronomy", SOURCE, now)
            e.samples[SOURCE] = sample
            for _ in range(2):
                with self.assertRaises(ValueError):
                    e.fetch("astronomy", SOURCE, now)
        self.assertEqual(self.engine().samples[SOURCE], sample)
