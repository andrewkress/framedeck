from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import yaml

from framedeck.config import load
from framedeck.runtime.engine import Engine


class SportsConfigTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "test.yaml"
        self.raw = yaml.safe_load(Path("config/framedeck.example.yaml").read_text())
        self.raw["cache_dir"] = tmp.name
        self.raw["plugins"]["sports"]["mlb"]["enabled"] = True

    def config(self):
        self.path.write_text(yaml.safe_dump(self.raw))
        return load(self.path)

    def engine(self, demo=True):
        engine = Engine(self.config(), demo)
        self.addCleanup(engine.close)
        return engine

    def test_existing_scoreboard_yaml(self):
        self.raw["plugins"] = {
            "sports": dict(league="MLB", provider="mlb_stats", team_ids=[158]),
            "nfl": dict(league="NFL", provider="espn", team_ids=[9]),
            "live": dict(enabled=True),
        }
        self.raw["slides"] = [
            dict(id=key, duration_seconds=15, refresh_seconds=300)
            for key in ("sports.scores", "nfl.scores", "live.games")
        ]
        e = self.engine(True)
        self.assertEqual(list(e.views), ["sports.mlb", "sports.nfl", "sports.live"])
        self.assertEqual(set(e.samples), {"mlb_games", "nfl_games"})
        self.raw["plugins"]["nfl"]["league"] = "MLB"
        with self.assertRaises(ValueError):
            self.config()

    def test_group_switch_and_validation(self):
        group = self.raw["plugins"]["sports"]
        group["enabled"] = False
        group["nfl"]["enabled"] = True
        group["standings"]["enabled"] = True
        e = self.engine(True)
        self.assertTrue({"mlb", "nfl", "live"}.isdisjoint(e.plugins))
        self.assertNotIn("standings", e.plugins)
        group["nfl"]["enabled"] = "false"
        with self.assertRaisesRegex(ValueError, "sports.nfl.enabled"):
            self.config()
        group["nfl"]["enabled"] = True
        self.raw["plugins"]["nfl"] = dict(group["nfl"], league="NFL")
        with self.assertRaisesRegex(ValueError, "duplicate nfl"):
            self.config()

    def test_duplicate_scoreboard_aliases(self):
        self.raw["slides"].append(
            dict(id="sports.scores", duration_seconds=5, refresh_seconds=100)
        )
        with self.assertRaisesRegex(ValueError, "slide sports.mlb"):
            self.config()
