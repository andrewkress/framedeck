"""Catch drift between the public configuration and the built-in plugins."""

from importlib.util import find_spec
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import yaml

from framedeck.config import VIEWS, slide_parts
from framedeck.registry import FACTORIES, discover

ROOT = Path(__file__).resolve().parents[1]


class StructureTests(TestCase):
    def test_example_and_contract_cover_every_view(self):
        example = yaml.safe_load((ROOT / "config/framedeck.example.yaml").read_text())
        ids = [f"{name}.{view}" for name, views in VIEWS.items() for view in views]
        self.assertEqual(list(example["plugins"]), list(VIEWS))
        self.assertEqual([s["id"] for s in example["slides"]], ids)
        self.assertEqual(
            set(example["plugins"]["sports"]) - {"enabled"}, set(VIEWS["sports"])
        )
        guide = (ROOT / "docs/plugins.md").read_text()
        documented = [
            key
            for line in guide.splitlines()
            if line.startswith("| ") and "." in line.split("|")[1]
            for key in line.split("|")[1].strip().split(", ")
        ]
        self.assertCountEqual(documented, ids)

    def test_each_feature_has_a_module_and_runtime_owner(self):
        owners = []
        for name, views in VIEWS.items():
            if name == "sports":
                owners.extend(views)
                modules = [f"sports.{feature}" for feature in views]
            else:
                owners.append(name)
                modules = [name]
            for module in modules:
                with self.subTest(module=module):
                    self.assertIsNotNone(find_spec(f"framedeck.plugins.{module}"))
            for view in views:
                expected = view if name == "sports" else name
                self.assertEqual(slide_parts(f"{name}.{view}"), (expected, view))
        self.assertCountEqual(owners, [*FACTORIES, "live"])

    def test_system_demo_does_not_read_weather_data(self):
        cfg = dict(timezone="UTC", plugins={"system": {}}, slides=[{"id": "system.summary"}])
        with patch("framedeck.registry.load_fixture") as fixture:
            plugins, providers = discover(cfg, demo=True)
            self.assertEqual(plugins["system"].sources("summary"), ("metrics",))
            self.assertIn("metrics", providers["system"].fetch("metrics", None))
            fixture.assert_not_called()
