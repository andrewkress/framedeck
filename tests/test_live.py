from copy import deepcopy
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
from framedeck.plugins.sports.mlb import normalize
from framedeck.runtime.engine import Engine

ROOT = Path(__file__).resolve().parents[1]


class LiveTests(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.raw = yaml.safe_load((ROOT / "config/framedeck.example.yaml").read_text())
        self.raw["cache_dir"] = tmp.name
        self.raw["plugins"]["news"]["enabled"] = True
        for league in ("mlb", "nfl"):
            self.raw["plugins"]["sports"][league]["enabled"] = True
        self.e = self.engine()
        self.now = self.e.wall(self.e.start)

    def engine(self, demo=True):
        path = self.folder / "cfg.yaml"
        path.write_text(yaml.safe_dump(self.raw))
        e = Engine(load(path), demo)
        self.addCleanup(e.close)
        return e

    def frame(self, stale=()):
        e = self.e
        return e.render(
            "sports.live",
            [e.samples[k] for k in ("mlb_games", "nfl_games")],
            bool(stale),
            self.now,
            stale_sources=frozenset(stale),
        )

    def test_live_config_compatibility(self):
        plugins = self.raw["plugins"]
        plugins["live"] = plugins["sports"].pop("live")
        slide = next(s for s in self.raw["slides"] if s["id"] == "sports.live")
        slide["id"] = "live.games"
        legacy = self.engine()
        self.assertEqual(legacy.fast_period, self.e.fast_period)
        self.assertEqual(list(legacy.views), list(self.e.views))
        plugins["sports"]["live"] = {"enabled": True}
        with self.assertRaisesRegex(ValueError, "duplicate live"):
            self.engine()

    def test_live_switch_validated_when_sports_disabled(self):
        sports = self.raw["plugins"]["sports"]
        sports["enabled"] = False
        sports["live"]["enabled"] = "false"
        with self.assertRaisesRegex(ValueError, "sports.live.enabled"):
            self.engine()

    def test_simultaneous(self):
        e = self.e
        self.assertNotIn("live", e.providers)
        self.assertEqual(e.owners["mlb_games"], "mlb")
        self.assertEqual(e.owners["nfl_games"], "nfl")
        state, img = self.frame()
        self.assertTrue(state.visible)
        with Image.open(ROOT / "tests/golden/live.png") as ref:
            self.assertIsNone(ImageChops.difference(img, ref).getbbox())
        for source in ("mlb_games", "nfl_games"):
            state, single = self.frame([source])
            self.assertTrue(state.visible)
            self.assertIsNotNone(ImageChops.difference(img, single).getbbox())
        state, img = self.frame(["mlb_games", "nfl_games"])
        self.assertFalse(state.visible)
        self.assertIsNone(img)

    def test_finished_and_hidden_export(self):
        for key in ("mlb_games", "nfl_games"):
            for game in self.e.samples[key].payload[key]:
                if game["phase"] == "live":
                    game["phase"] = "final"
        self.assertFalse(self.frame()[0].visible)
        out = self.folder / "gallery"
        export(self.e, out)
        self.assertNotIn("sports.live", (out / "index.html").read_text())
        self.assertTrue((out / "sports.mlb.png").exists())
        self.assertTrue((out / "sports.nfl.png").exists())

    def test_favorites_only(self):
        for key in ("mlb_games", "nfl_games"):
            for game in self.e.samples[key].payload[key]:
                game["away"]["id"] = 900
                game["home"]["id"] = 901
        self.assertFalse(self.frame()[0].visible)

    def test_switches_and_cache(self):
        self.raw["plugins"]["sports"]["mlb"]["enabled"] = False
        one = self.engine()
        self.assertEqual(one.views["sports.live"][3], ("nfl_games",))
        one.caches["nfl"].write("nfl_games", one.samples["nfl_games"])
        restarted = self.engine(False)
        self.assertIn("nfl_games", restarted.samples)
        self.assertTrue(restarted.is_stale("nfl_games", self.now))
        self.raw["plugins"]["sports"]["live"]["enabled"] = False
        disabled = self.engine()
        self.assertNotIn("sports.live", disabled.views)
        self.assertFalse(disabled.fast_period)
        self.assertEqual(disabled.period["nfl_games"], 300)

    def test_polling(self):
        self.raw["slides"] = [
            s for s in self.raw["slides"] if s["id"] in ("sports.mlb", "sports.live")
        ]
        e = self.engine()
        game = deepcopy(e.samples["mlb_games"].payload["mlb_games"][0])
        for i, (phase, minutes, period) in enumerate(
            [
                ("scheduled", 120, 300),
                ("scheduled", 5, 60),
                ("live", -15, 60),
                ("final", -180, 300),
            ]
        ):
            game.update(
                phase=phase, start=(self.now + timedelta(minutes=minutes)).isoformat()
            )
            payload = {"mlb_games": [dict(game)]}
            e.due["mlb_games"] = 0
            with patch.object(
                e.providers["mlb"], "fetch", return_value=payload
            ) as fetch:
                e.refresh(i * 400, self.now)
                e.jobs["mlb_games"].result(timeout=3)
                e.refresh(i * 400 + 1, self.now)
                fetch.assert_called_once()
            self.assertEqual(e.due["mlb_games"], i * 400 + 1 + period)
            state, _ = e.render(
                "sports.live", [e.samples["mlb_games"]], False, self.now
            )
            self.assertEqual(state.visible, phase == "live")

    def test_on_air_transition(self):
        e = self.e
        key = "sports.live"

        def settle():
            e.tick()
            for job in list(e.jobs.values()):
                job.result(timeout=5)
            e.tick()

        with patch.object(e, "wall", return_value=self.now):
            settle()
            e.rotation.active = key
            e.rotation.deadline = float("inf")
            e.rotation.index = e.positions[key]
            sample = e.samples["mlb_games"]
            e.samples["mlb_games"] = Snapshot(
                sample.payload, self.now + timedelta(seconds=1)
            )
            settle()
            self.assertEqual(e.rotation.active, key)
            for source in ("mlb_games", "nfl_games"):
                e.samples[source] = Snapshot(
                    {source: []}, self.now + timedelta(seconds=2)
                )
            settle()
            self.assertFalse(e.frames[key][0].visible)
            self.assertEqual(e.rotation.active, "clock.local")

    def test_warmup_and_delay(self):
        import json

        raw = json.loads((ROOT / "src/framedeck/fixtures/mlb.json").read_text())["dates"][0][
            "games"
        ][0]
        for label in ("Warmup", "Delayed Start", "Suspended", "Pre-Game"):
            raw["status"]["detailedState"] = label
            self.assertEqual(normalize(raw)["phase"], "inactive")
