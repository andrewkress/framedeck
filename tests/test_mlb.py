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
from framedeck.contracts import Snapshot
from framedeck.http import Retry
from framedeck.plugins.sports.mlb import MLBStats, normalize
from framedeck.plugins.sports.scoreboard import select_games, validate_scores
from framedeck.runtime.engine import Engine

ROOT = Path(__file__).resolve().parents[1]


class MLBTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "config.yaml"
        self.raw = yaml.safe_load((ROOT / "config/framedeck.example.yaml").read_text())
        self.raw["cache_dir"] = directory.name
        self.opts = self.raw["plugins"]["sports"]["mlb"]
        self.opts["enabled"] = True
        self.now = datetime(2026, 12, 18, 14, tzinfo=ZoneInfo("America/Chicago"))
        self.fixture = json.loads((ROOT / "src/framedeck/fixtures/mlb.json").read_text())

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
            if slide["id"] in ["clock.world", "sports.mlb"]:
                slide["enabled"] = False
        with (
            patch("framedeck.registry.NWS") as nws,
            patch("framedeck.registry.MLBStats") as mlb,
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
        self.assertNotIn("mlb", engine.plugins)
        self.assertNotIn("mlb_games", engine.period)
        self.assertIn("weather.current", engine.views)

    def test_bad_settings(self):
        for ids in [[], [112, 112], [True], ["112"], [1, 2, 3, 4]]:
            self.opts["team_ids"] = ids
            with self.assertRaisesRegex(ValueError, "team_ids"):
                self.config()
        self.opts["team_ids"] = [112]
        self.opts["enabled"] = "false"
        with self.assertRaisesRegex(ValueError, "sports.mlb.enabled"):
            self.config()
        self.opts["enabled"] = True
        self.raw["slides"][0]["enabled"] = 1
        with self.assertRaisesRegex(ValueError, "weather.current.enabled"):
            self.config()

    @patch("requests.Session.get", side_effect=AssertionError)
    def test_demo(self, get):
        self.raw["plugins"]["news"]["enabled"] = True
        for league in ("mlb", "nfl"):
            self.raw["plugins"]["sports"][league]["enabled"] = True
        e = self.engine(True)
        sample = e.samples["mlb_games"]
        _, image = e.render("sports.mlb", [sample], False, self.now)
        with Image.open(ROOT / "tests/golden/mlb.png") as reference:
            self.assertIsNone(ImageChops.difference(image, reference).getbbox())
        self.assertEqual(sample.payload["mlb_games"][0]["status"], "Live · Bot 10")
        self.assertEqual(sample.payload["mlb_games"][2]["home"]["score"], 0)
        self.assertIsNone(sample.payload["mlb_games"][1]["home"]["score"])
        self.assertFalse(e.caches["mlb"].path.exists())
        get.assert_not_called()

    def test_matchup_and_schedule(self):
        self.opts["team_ids"] = [158, 116]
        self.fixture["dates"][0]["games"] = [self.fixture["dates"][0]["games"][1]]
        self.fixture["totalGames"] = 1
        provider = MLBStats(self.opts)
        with patch.object(provider.client, "get", return_value=self.fixture) as get:
            payload = provider.fetch("mlb_games", self.now)
        get.assert_called_once()
        self.assertEqual(get.call_args.kwargs["params"]["teamId"], "158,116")
        selected = select_games(payload["mlb_games"], provider.ids, self.now)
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
            validate_scores("mlb_games", {"mlb_games": [game]})
        provider = MLBStats(self.opts)
        with patch.object(
            provider.client, "get", return_value={"dates": [], "totalGames": 1}
        ):
            with self.assertRaisesRegex(ValueError, "incomplete"):
                provider.fetch("mlb_games", self.now)

    def test_timeout_and_restart(self):
        self.raw["slides"] = [s for s in self.raw["slides"] if s["id"] == "sports.mlb"]
        e = self.engine()
        with patch.object(
            e.providers["mlb"].client, "get", side_effect=[self.fixture, Retry()]
        ):
            e.refresh(0, self.now)
            first = e.jobs["mlb_games"].result(timeout=3)
            e.refresh(1, self.now)
            e.refresh(301, self.now)
            with self.assertRaises(Retry):
                e.jobs["mlb_games"].result(timeout=3)
            e.refresh(302, self.now)
        self.assertIn("mlb_games", e.failed)
        self.assertEqual(e.samples["mlb_games"], first)
        self.assertEqual(self.engine().samples["mlb_games"], first)
        self.opts["team_ids"] = [145]
        self.assertNotIn("mlb_games", self.engine().samples)

    def test_offseason_lookahead(self):
        provider = MLBStats(self.opts)
        empty = {"totalGames": 0, "dates": []}
        with patch.object(
            provider.client, "get", side_effect=[empty, self.fixture, empty]
        ) as get:
            first = provider.fetch("mlb_games", self.now)
            second = provider.fetch("mlb_games", self.now)
        self.assertEqual(first, second)
        self.assertEqual(len(first["mlb_games"]), 3)
        self.assertEqual(get.call_count, 3)
        self.assertEqual(
            get.call_args_list[1].kwargs["params"]["endDate"], "2027-04-17"
        )

    def test_offline_upgrade_restores_mlb_schedule(self):
        original = self.engine(True).samples["mlb_games"]
        cache = self.engine().caches["mlb"]
        cache.write(
            "games",
            Snapshot({"games": original.payload["mlb_games"]}, original.fetched),
        )
        restored = self.engine()
        self.assertEqual(restored.samples["mlb_games"], original)
        self.assertNotIn("games", restored.samples)
