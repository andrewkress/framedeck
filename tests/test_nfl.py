import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml
from PIL import Image, ImageChops

from framedeck.config import load
from framedeck.plugins.sports.nfl import MissingNFLKey, normalize, espn_game
from framedeck.plugins.sports.scoreboard import select_games
from framedeck.runtime.engine import Engine

ROOT = Path(__file__).resolve().parents[1]


class NFLTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "demo.yaml"
        self.raw = yaml.safe_load((ROOT / "config/framedeck.example.yaml").read_text())
        self.raw["cache_dir"] = directory.name
        self.raw["plugins"]["sports"]["nfl"]["enabled"] = True
        self.raw["plugins"]["sports"]["mlb"]["enabled"] = True
        self.raw["plugins"]["sports"]["nfl"].update(
            provider="balldontlie", team_ids=[6, 14, 18]
        )
        self.raw["slides"] = [
            s for s in self.raw["slides"] if s["id"] in ("sports.mlb", "sports.nfl")
        ]
        self.fixture = json.loads(
            (ROOT / "src/framedeck/fixtures/nfl_balldontlie.json").read_text()
        )

    def engine(self, demo=False):
        self.path.write_text(yaml.safe_dump(self.raw))
        engine = Engine(load(self.path), demo)
        self.addCleanup(engine.close)
        return engine

    @patch("requests.Session.get", side_effect=AssertionError)
    def test_both_leagues_offline(self, get):
        e = self.engine(True)
        self.assertEqual(e.owners, {"mlb_games": "mlb", "nfl_games": "nfl"})
        self.assertNotEqual(e.caches["mlb"].path, e.caches["nfl"].path)
        games = e.samples["nfl_games"]
        now = e.wall(e.start)
        cards = select_games(games.payload["nfl_games"], [6, 901, 14], now)
        self.assertEqual([g["id"] for g in cards], [1001, 1002])
        self.assertEqual(cards[0]["phase"], "live")
        self.assertEqual(cards[1]["phase"], "scheduled")
        self.assertEqual(games.payload["nfl_games"][2]["status"], "Final/OT")
        get.assert_not_called()

    def test_independent_switches(self):
        self.raw["plugins"]["sports"]["mlb"]["enabled"] = False
        with patch("framedeck.registry.MLBStats") as mlb:
            self.assertEqual(list(self.engine().providers), ["nfl"])
            mlb.assert_not_called()
        self.raw["plugins"]["sports"]["mlb"]["enabled"] = True
        next(s for s in self.raw["slides"] if s["id"] == "sports.nfl")[
            "enabled"
        ] = False
        with patch("framedeck.registry.BallDontLieNFL") as nfl:
            self.assertEqual(list(self.engine().providers), ["mlb"])
            nfl.assert_not_called()

    @patch.dict(os.environ, {"BALLDONTLIE_API_KEY": "test-only"})
    def test_batched_request_and_cached_recovery(self):
        e = self.engine()
        client = e.providers["nfl"].client
        with patch.object(client, "get", return_value=self.fixture) as get:
            snap = e.fetch("nfl", "nfl_games", e.wall(e.start))
        get.assert_called_once()
        args = get.call_args.kwargs
        self.assertEqual(args["headers"], {"Authorization": "test-only"})
        self.assertEqual(args["params"]["team_ids[]"], [6, 14, 18])
        self.assertEqual(len(args["params"]["dates[]"]), 25)
        self.assertNotIn("test-only", (e.caches["nfl"].path / "nfl_games").read_text())
        self.fixture["meta"]["next_cursor"] = 20
        with patch.object(client, "get", return_value=self.fixture):
            with self.assertRaises(ValueError):
                e.fetch("nfl", "nfl_games", e.wall(e.start))
        with patch.dict(os.environ, {"BALLDONTLIE_API_KEY": ""}):
            restarted = self.engine()
            with patch.object(restarted.providers["nfl"].client, "get") as get:
                with self.assertRaises(MissingNFLKey):
                    restarted.fetch("nfl", "nfl_games", restarted.wall(restarted.start))
                get.assert_not_called()
            self.assertEqual(restarted.samples["nfl_games"], snap)
        self.raw["plugins"]["sports"]["nfl"]["team_ids"] = [14]
        self.assertNotIn("nfl_games", self.engine().samples)

    def test_postponed_and_shutout(self):
        raw = self.fixture["data"][0]
        raw.update(status_state="postponed", visitor_team_score=0, home_team_score=None)
        game = normalize(raw)
        self.assertEqual((game["phase"], game["status"]), ("inactive", "Postponed"))
        self.assertEqual(game["away"]["score"], 0)
        self.assertIsNone(game["home"]["score"])

    def test_wrong_provider_rejected(self):
        self.raw["plugins"]["sports"]["nfl"]["provider"] = "mlb_stats"
        with self.assertRaisesRegex(ValueError, "nfl provider"):
            self.engine()

    @patch("requests.Session.get", side_effect=AssertionError)
    def test_packers_demo(self, get):
        self.raw = yaml.safe_load((ROOT / "config/framedeck.example.yaml").read_text())
        self.raw["plugins"]["news"]["enabled"] = True
        for league in ("mlb", "nfl"):
            self.raw["plugins"]["sports"][league]["enabled"] = True
        e = self.engine(True)
        now = e.wall(e.start)
        self.assertEqual(len(e.views), 13)
        self.assertEqual(e.positions["sports.nfl"], 8)
        _, image = e.render("sports.nfl", [e.samples["nfl_games"]], False, now)
        with Image.open(ROOT / "tests/golden/nfl.png") as ref:
            self.assertIsNone(ImageChops.difference(image, ref).getbbox())
        get.assert_not_called()

    def test_espn_schedule(self):
        self.raw["plugins"]["sports"]["nfl"].update(provider="espn", team_ids=[9])
        e = self.engine()
        competition = {
            "status": {
                "type": {
                    "name": "STATUS_FINAL",
                    "state": "post",
                    "shortDetail": "Final",
                }
            },
            "competitors": [
                {
                    "homeAway": "home",
                    "team": {"id": "9", "displayName": "Green Bay Packers"},
                    "score": {"value": 21.0},
                },
                {
                    "homeAway": "away",
                    "team": {"id": "8", "displayName": "Detroit Lions"},
                    "score": {"value": 0.0},
                },
            ],
        }
        event = {
            "id": "321",
            "date": "2026-12-19T01:30Z",
            "competitions": [competition],
        }
        payload = {"team": {"id": "9"}, "events": [event]}
        with patch.object(
            e.providers["nfl"].client, "get", return_value=payload
        ) as request:
            snapshot = e.fetch("nfl", "nfl_games", e.wall(e.start))
        self.assertTrue(request.call_args.args[0].endswith("/teams/9/schedule"))
        game = snapshot.payload["nfl_games"][0]
        self.assertEqual((game["home"]["score"], game["away"]["score"]), (21, 0))
        competition["status"]["type"].update(
            name="STATUS_SCHEDULED", state="pre", shortDetail="TBD"
        )
        self.assertTrue(espn_game(event)["time_tbd"])
        competition["status"]["type"].update(name="STATUS_POSTPONED")
        self.assertEqual(espn_game(event)["phase"], "inactive")
