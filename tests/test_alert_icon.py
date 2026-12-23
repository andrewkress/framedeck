from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import yaml
from PIL import Image, ImageChops

from framedeck.__main__ import export
from framedeck.config import load
from framedeck.contracts import Snapshot
from framedeck.runtime.engine import Engine
from framedeck.ui import MUTED, RED, YELLOW

EXAMPLE = Path("config/framedeck.example.yaml")


class AlertIconTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        cfg = load(EXAMPLE)
        cfg["plugins"]["weather"].pop("alert_icon")
        self.engine = Engine(cfg, True)
        self.addCleanup(self.engine.close)
        self.now = self.engine.wall(self.engine.start)
        self.alerts = [
            {
                "properties": {
                    "event": "Synthetic alert",
                    "severity": severity,
                    "expires": (self.now + timedelta(seconds=seconds)).isoformat(),
                }
            }
            for severity, seconds in [("Minor", 40), ("Extreme", 20)]
        ]

    def test_export_all_views(self):
        e = self.engine
        export(e, self.path / "clear")
        e.samples["alerts"] = Snapshot({"alerts": self.alerts}, self.now)
        export(e, self.path / "active")
        for key in e.views:
            with self.subTest(key=key), Image.open(
                self.path / "active" / (key + ".png")
            ) as active, Image.open(self.path / "clear" / (key + ".png")) as clear:
                self.assertEqual(active.getpixel((455, 310)), RED)
                if key != "weather.alerts":
                    self.assertEqual(
                        ImageChops.difference(active, clear).getbbox(),
                        (449, 296, 472, 315),
                    )

    def test_expiry_and_refresh_failure(self):
        e = self.engine
        e.samples["alerts"] = Snapshot({"alerts": self.alerts}, self.now)
        self.assertEqual(e.alert_color(self.now), RED)
        e.failed.add("alerts")
        self.assertEqual(e.alert_color(self.now), MUTED)
        e.failed.clear()
        self.assertEqual(e.alert_color(self.now + timedelta(seconds=20)), YELLOW)
        self.assertIsNone(e.alert_color(self.now + timedelta(seconds=40)))
        e.samples.pop("alerts")
        self.assertIsNone(e.alert_color(self.now))

    def test_clock_frame_updates_between_refreshes(self):
        e = self.engine
        key = "clock.local"

        def settle():
            e.tick()
            for job in list(e.jobs.values()):
                job.result(timeout=3)
            e.tick()
            return e.frames[key][1]

        with patch.object(e, "wall", return_value=self.now) as wall:
            original = settle()
            e.samples["alerts"] = Snapshot({"alerts": self.alerts}, self.now)
            self.assertEqual(settle().getpixel((455, 310)), RED)
            wall.return_value = self.now + timedelta(seconds=40)
            self.assertIsNone(ImageChops.difference(original, settle()).getbbox())

    def test_switch(self):
        cfg = yaml.safe_load(EXAMPLE.read_text())
        path = self.path / "cfg.yaml"
        cfg["plugins"]["weather"]["alert_icon"] = "false"
        path.write_text(yaml.safe_dump(cfg))
        with self.assertRaises(ValueError):
            load(path)
        cfg["plugins"]["weather"]["alert_icon"] = False
        path.write_text(yaml.safe_dump(cfg))
        e = Engine(load(path), True)
        self.addCleanup(e.close)
        e.samples["alerts"] = Snapshot({"alerts": self.alerts}, self.now)
        self.assertIsNone(e.alert_color(self.now))
        self.assertIn("alerts", e.period)
