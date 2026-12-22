"""BALLDONTLIE NFL games adapter for the shared scoreboard."""

import json
import os
import time
from datetime import timedelta
from pathlib import Path

from ..http import JsonClient

ORIGIN = "https://api.balldontlie.io"


def normalize(raw):
    state = raw["status_state"]
    phase = {
        "in_progress": "live",
        "scheduled": "scheduled",
        "final": "final",
    }.get(state, "inactive")
    label = raw.get("status") or state.replace("_", " ").title()
    if phase == "inactive" and state != "unknown":
        label = state.title()
    game = dict(id=raw["id"], start=raw["date"], phase=phase, status=label)
    for side, field in (("away", "visitor_team"), ("home", "home_team")):
        team = raw[field]
        game[side] = dict(
            id=team["id"], name=team["full_name"], score=raw.get(field + "_score")
        )
    return game


class NFL:
    def __init__(self, options, demo=False):
        self.ids = options["team_ids"]
        self.client = None if demo else JsonClient(ORIGIN)
        if demo:
            self.fixture = json.loads(
                Path(__file__).resolve().parents[1].joinpath("nfl.json").read_text()
            )

    def fetch(self, source, now):
        if self.client is None:
            response = self.fixture
        else:
            key = os.environ.get("BALLDONTLIE_API_KEY", "").strip()
            if not key:
                raise MissingNFLKey()
            # Span a bye week, retaining recent results in the same request.
            dates = [
                (now.date() + timedelta(days=d)).isoformat() for d in range(-8, 17)
            ]
            self.client.deadline = time.monotonic() + 30
            response = self.client.get(
                ORIGIN + "/nfl/v1/games",
                headers={"Authorization": key},
                params={
                    "team_ids[]": self.ids,
                    "dates[]": dates,
                    "season_types[]": [1, 2, 3],
                    "per_page": 100,
                },
            )
        if (
            not isinstance(response["data"], list)
            or response["meta"].get("next_cursor") is not None
        ):
            raise ValueError("incomplete NFL schedule")
        return {source: [normalize(game) for game in response["data"]]}


class MissingNFLKey(Exception):
    """Set BALLDONTLIE_API_KEY in the service environment."""
