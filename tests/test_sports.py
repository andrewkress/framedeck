import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

import yaml
from PIL import Image, ImageChops

from framedeck.config import load
from framedeck.http import Retry
from framedeck.plugins.sports import MLB, normalize, select_games, validate_scores
from framedeck.runtime.engine import Engine

ROOT = Path(__file__).resolve().parents[1]


class SportsTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "config.yaml"
        self.raw = yaml.safe_load((ROOT / "config/framedeck.example.yaml").read_text())
        self.raw["cache_dir"] = directory.name
        self.opts = self.raw["plugins"]["sports"]
        self.opts["enabled"] = True
        self.now = datetime(2026, 12, 18, 14, tzinfo=ZoneInfo("America/Chicago"))
        self.fixture = json.loads((ROOT / "src/framedeck/sports.json").read_text())

    def config(self):
        self.path.write_text(yaml.safe_dump(self.raw))
        return load(self.path)

    def engine(self, demo=False):
        e = Engine(self.config(), demo)
        self.addCleanup(e.close)
        return e

    def test_disabled_plugins_and_slides(self):
        for name in ["system", "weather", "astronomy"]:
            self.raw["plugins"][name]["enabled"] = False
        for slide in self.raw["slides"]:
            if slide["id"] in ["clock.world", "sports.scores"]:
                slide["enabled"] = False
        with (
            patch("framedeck.registry.NWS") as nws,
            patch("framedeck.registry.MLB") as mlb,
        ):
            engine = self.engine()
            nws.assert_not_called()
            mlb.assert_not_called()
            self.assertEqual(list(engine.views), ["clock.local"])
            self.assertFalse(engine.providers)
            self.assertFalse(engine.period)
        self.raw["plugins"]["clock"]["enabled"] = False
        with self.assertRaisesRegex(ValueError, "enable at least one"):
            self.config()

    def test_legacy_defaults_and_master_switch(self):
        self.opts["enabled"] = False
        for slide in self.raw["slides"]:
            slide.pop("enabled")
        self.raw["plugins"]["weather"].pop("enabled")
        engine = self.engine()
        self.assertEqual(len(engine.views), 8)
        self.assertNotIn("sports", engine.plugins)
        self.assertNotIn("games", engine.period)
        self.assertIn("weather.current", engine.views)

    def test_bad_settings(self):
        for ids in [[], [112, 112], [True], ["112"], [1, 2, 3, 4]]:
            self.opts["team_ids"] = ids
            with self.assertRaisesRegex(ValueError, "team_ids"):
                self.config()
        self.opts["team_ids"] = [112]
        self.opts["enabled"] = "false"
        with self.assertRaisesRegex(ValueError, "sports.enabled"):
            self.config()
        self.opts["enabled"] = True
        self.raw["slides"][0]["enabled"] = 1
        with self.assertRaisesRegex(ValueError, "weather.current.enabled"):
            self.config()

    @patch("requests.Session.get", side_effect=AssertionError)
    def test_demo(self, get):
        for name in ("news", "nfl"):
            self.raw["plugins"][name]["enabled"] = True
        e = self.engine(True)
        sample = e.samples["games"]
        _, image = e.render("sports.scores", [sample], False, self.now)
        with Image.open(ROOT / "tests/golden/sports.png") as reference:
            self.assertIsNone(ImageChops.difference(image, reference).getbbox())
        self.assertEqual(sample.payload["games"][0]["status"], "Live · Bot 10")
        self.assertEqual(sample.payload["games"][2]["home"]["score"], 0)
        self.assertIsNone(sample.payload["games"][1]["home"]["score"])
        self.assertFalse(e.caches["sports"].path.exists())
        get.assert_not_called()

    def test_matchup_and_schedule(self):
        self.opts["team_ids"] = [158, 116]
        self.fixture["dates"][0]["games"] = [self.fixture["dates"][0]["games"][1]]
        self.fixture["totalGames"] = 1
        provider = MLB(self.opts)
        with patch.object(provider.client, "get", return_value=self.fixture) as get:
            payload = provider.fetch("games", self.now)
        get.assert_called_once()
        self.assertEqual(get.call_args.kwargs["params"]["teamId"], "158,116")
        selected = select_games(payload["games"], provider.ids, self.now)
        self.assertEqual([g["id"] for g in selected], [2])
        start = datetime.fromisoformat(selected[0]["start"]).astimezone(self.now.tzinfo)
        self.assertEqual((start.day, start.hour, start.minute), (19, 13, 10))

    def test_postponement_and_bad_payload(self):
        raw = self.fixture["dates"][0]["games"][1]
        raw["status"] = {"abstractGameState": "Final", "detailedState": "Postponed"}
        self.assertEqual(normalize(raw)["phase"], "inactive")
        game = normalize(raw)
        game["home"]["score"] = -1
        with self.assertRaises(ValueError):
            validate_scores("games", {"games": [game]})
        provider = MLB(self.opts)
        with patch.object(
            provider.client, "get", return_value={"dates": [], "totalGames": 1}
        ):
            with self.assertRaisesRegex(ValueError, "incomplete"):
                provider.fetch("games", self.now)

    def test_timeout_and_restart(self):
        self.raw["slides"] = [
            s for s in self.raw["slides"] if s["id"] == "sports.scores"
        ]
        e = self.engine()
        with patch.object(
            e.providers["sports"].client, "get", side_effect=[self.fixture, Retry()]
        ):
            e.refresh(0, self.now)
            first = e.jobs["games"].result(timeout=3)
            e.refresh(1, self.now)
            e.refresh(301, self.now)
            with self.assertRaises(Retry):
                e.jobs["games"].result(timeout=3)
            e.refresh(302, self.now)
        self.assertIn("games", e.failed)
        self.assertEqual(e.samples["games"], first)
        self.assertEqual(self.engine().samples["games"], first)
        self.opts["team_ids"] = [145]
        self.assertNotIn("games", self.engine().samples)

    def test_offseason_lookahead(self):
        provider = MLB(self.opts)
        empty = {"totalGames": 0, "dates": []}
        with patch.object(
            provider.client, "get", side_effect=[empty, self.fixture, empty]
        ) as get:
            first = provider.fetch("games", self.now)
            second = provider.fetch("games", self.now)
        self.assertEqual(first, second)
        self.assertEqual(len(first["games"]), 3)
        self.assertEqual(get.call_count, 3)
        self.assertEqual(
            get.call_args_list[1].kwargs["params"]["endDate"], "2027-04-17"
        )
