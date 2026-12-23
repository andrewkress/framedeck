"""MLB Stats API schedule adapter."""

import time
from datetime import timedelta

from ...fixtures import load_fixture
from ...http import JsonClient
from .scoreboard import involves, validate_scores

ORIGIN = "https://statsapi.mlb.com"
FIELDS = (
    "dates,games,gamePk,gameDate,status,detailedState,abstractGameState,"
    "teams,away,home,team,id,name,score,linescore,currentInning,inningHalf,totalGames"
)


def normalize(raw):
    status = raw["status"]
    label = status["detailedState"]
    phase = {"Live": "live", "Preview": "scheduled", "Final": "final"}.get(
        status["abstractGameState"], "inactive"
    )
    if label.lower().startswith(
        ("postponed", "cancel", "suspended", "delayed", "warmup", "pre-game")
    ):
        phase = "inactive"
    line = raw.get("linescore") or {}
    if phase == "live" and line.get("currentInning"):
        half = {"Top": "Top", "Bottom": "Bot"}.get(line.get("inningHalf"), "Inn")
        label = f"Live · {half} {line['currentInning']}"
    game = dict(id=raw["gamePk"], start=raw["gameDate"], phase=phase, status=label)
    for side in ("away", "home"):
        entry = raw["teams"][side]
        team = entry["team"]
        game[side] = dict(id=team["id"], name=team["name"], score=entry.get("score"))
    return game


class MLBStats:
    def __init__(self, options, demo=False):
        self.ids = options["team_ids"]
        self.client = None if demo else JsonClient(ORIGIN)
        if demo:
            self.fixture = load_fixture("mlb")

    def schedule(self, start, end):
        response = self.client.get(
            ORIGIN + "/api/v1/schedule",
            params={
                "sportId": 1,
                "teamId": ",".join(map(str, self.ids)),
                "startDate": start.isoformat(),
                "endDate": end.isoformat(),
                "hydrate": "linescore",
                "fields": FIELDS,
            },
        )
        games = [normalize(g) for day in response["dates"] for g in day["games"]]
        if len(games) != response["totalGames"]:
            raise ValueError("incomplete schedule")
        return games

    def fetch(self, source, now):
        if self.client is None:
            return {
                source: [
                    normalize(g) for day in self.fixture["dates"] for g in day["games"]
                ]
            }
        today = now.date()
        self.client.deadline = time.monotonic() + 30
        games = self.schedule(today - timedelta(days=1), today + timedelta(days=3))
        if not games:
            # Keep the longer offseason lookup out of the normal polling loop.
            if getattr(self, "looked_ahead", None) != today:
                future = self.schedule(
                    today + timedelta(days=4), today + timedelta(days=120)
                )
                upcoming = {}
                for team in self.ids:
                    matches = [g for g in future if involves(g, team)]
                    for game in sorted(matches, key=lambda g: g["start"])[:3]:
                        upcoming[game["id"]] = game
                validate_scores(source, {source: list(upcoming.values())})
                self.upcoming = list(upcoming.values())
                self.looked_ahead = today
            games = self.upcoming
        return {source: games}
