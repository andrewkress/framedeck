from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import yaml
from PIL import Image, ImageChops

from framedeck.config import load
from framedeck.runtime.engine import Engine
from framedeck.plugins.sports.standings import (
    GROUPS,
    CONFERENCES,
    demo_table,
    percentage,
    normalize,
)

ROOT = Path(__file__).resolve().parents[1]


class StandingsTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "test.yaml"
        self.raw = yaml.safe_load((ROOT / "config/framedeck.example.yaml").read_text())
        self.raw["cache_dir"] = directory.name
        self.options = self.raw["plugins"]["sports"]["standings"]
        self.options["enabled"] = True

    def engine(self, demo=True):
        self.path.write_text(yaml.safe_dump(self.raw))
        engine = Engine(load(self.path), demo)
        self.addCleanup(engine.close)
        return engine

    def table(self, engine, key):
        plugin, view, slide, sources = engine.views["sports.standings." + key]
        data = dict(engine.samples[sources[0]].payload)
        plugin.state(view, data, engine.wall(engine.start), slide)
        return data["rows"]

    @patch("requests.Session.get", side_effect=AssertionError)
    def test_preview(self, get):
        self.raw["plugins"]["news"]["enabled"] = True
        for league in ("mlb", "nfl"):
            self.raw["plugins"]["sports"][league]["enabled"] = True
        e = self.engine()
        self.assertEqual(len(e.views), 15)
        for group, ref, size in [("nfc-north", "north", 4), ("nfc", "nfc", 8)]:
            rows = self.table(e, group)
            self.assertEqual(len(rows), size)
            self.assertEqual(rows, sorted(rows, key=percentage, reverse=True))
            _, img = e.render(
                "sports.standings." + group,
                [e.samples["standings_nfl"]],
                False,
                e.wall(e.start),
            )
            with Image.open(ROOT / f"tests/golden/standings-{ref}.png") as baseline:
                self.assertIsNone(ImageChops.difference(img, baseline).getbbox())
        get.assert_not_called()

    def test_all_pages(self):
        self.options.update(
            show_all=True,
            groups=[
                "NFL",
                "MLB",
                "NFC",
                "NL Central",
                {"group": "AL", "show_all": False, "duration_seconds": 9},
            ],
        )
        e = self.engine()
        self.assertEqual(e.views["sports.standings.al"][2]["duration_seconds"], 9)
        self.assertNotIn("sports.standings.al-2", e.views)
        for group, pages in [("NFL", 4), ("MLB", 4), ("NFC", 2), ("NL Central", 1)]:
            rows = []
            for number in range(1, pages + 1):
                key = group.lower().replace(" ", "-") + (
                    "-" + str(number) if number > 1 else ""
                )
                rows.extend(self.table(e, key))
            self.assertEqual(len(rows), len(GROUPS[group][1]))
            self.assertEqual({r["code"] for r in rows}, GROUPS[group][1])
            self.assertEqual(rows, sorted(rows, key=percentage, reverse=True))

    def test_switches(self):
        self.options["groups"] = [
            {"group": "AFC East", "enabled": False},
            "nl central",
            "MLB",
        ]
        e = self.engine()
        self.assertNotIn("standings_nfl", e.owners)
        self.assertEqual(len(self.table(e, "mlb")), 8)
        self.assertNotIn("sports.standings.mlb-2", e.views)
        self.options["enabled"] = False
        self.assertNotIn("standings", self.engine().providers)

    def test_invalid(self):
        for groups in [
            ["NFL", "nfl"],
            ["NFC South East"],
            [],
            [{"group": "NFC", "show_all": 1}],
            [{"group": "NL", "duration_seconds": 0}],
            [{"group": "AL", "enabled": False}],
        ]:
            self.options["groups"] = groups
            with self.assertRaises(ValueError):
                self.engine()

    def test_cache_and_shared_fetch(self):
        self.raw["slides"] = [
            s for s in self.raw["slides"] if s["id"] == "sports.standings"
        ]
        self.options["groups"] = ["NFC North", "NFC", "NFL"]
        engine = self.engine(False)
        self.assertEqual(list(engine.period), ["standings_nfl"])
        source = "standings_nfl"
        rows = demo_table("NFL")["teams"]
        children = []
        for conf in CONFERENCES["NFL"]:
            entries = []
            for row in rows:
                if row["code"] in GROUPS[conf][1]:
                    entries.append(
                        dict(
                            team=dict(
                                abbreviation=row["code"], displayName=row["name"]
                            ),
                            stats=[
                                dict(name=k, value=row[k])
                                for k in ("wins", "losses", "ties")
                            ]
                            + [dict(name="pointDifferential", value=row["diff"])],
                        )
                    )
            children.append(
                dict(
                    abbreviation=conf,
                    standings=dict(season=2026, seasonType=2, entries=entries),
                )
            )
        response = dict(children=children)
        with patch.object(
            engine.providers["standings"].client, "get", return_value=response
        ) as req:
            now = engine.wall(engine.start)
            snap = engine.fetch("standings", source, now)
            req.assert_called_once()
            entries.pop()
            with self.assertRaises(ValueError):
                engine.fetch("standings", source, now)
            self.assertEqual(self.engine(False).samples[source], snap)
            children[0]["standings"]["season"] = 2025
            with self.assertRaises(ValueError):
                normalize(response, "NFL")

    def test_ties(self):
        self.assertEqual(percentage(dict(wins=2, losses=2, ties=1)), 0.5)
        self.assertEqual(percentage(dict(wins=0, losses=0, ties=0)), 0)

    def test_standings_only_and_legacy_layout(self):
        self.raw["plugins"] = {"sports": {"standings": self.options}}
        self.raw["slides"] = [
            dict(id="sports.standings", duration_seconds=15, refresh_seconds=1800)
        ]
        grouped = self.engine()
        self.assertEqual(
            list(grouped.views), ["sports.standings.nfc-north", "sports.standings.nfc"]
        )
        self.assertEqual(set(grouped.providers), {"standings"})
        self.raw["plugins"] = {"standings": self.options}
        self.raw["slides"][0]["id"] = "standings.table"
        old = self.engine()
        self.assertEqual(list(old.views), list(grouped.views))
        self.assertEqual(old.period, grouped.period)
        self.assertEqual(old.caches["standings"].path, grouped.caches["standings"].path)

    def test_reject_duplicate_standings(self):
        self.raw["plugins"]["standings"] = self.options
        with self.assertRaisesRegex(ValueError, "duplicate standings"):
            self.engine()
        del self.raw["plugins"]["standings"]
        self.raw["slides"].append(
            dict(id="standings.table", duration_seconds=5, refresh_seconds=60)
        )
        with self.assertRaisesRegex(ValueError, "slide sports.standings"):
            self.engine()
