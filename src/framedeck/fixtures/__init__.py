"""Bundled synthetic data for offline demos."""

import json
from pathlib import Path

DIRECTORY = Path(__file__).parent


def load_fixture(name):
    return json.loads((DIRECTORY / f"{name}.json").read_text(encoding="utf-8"))
