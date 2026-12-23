"""Shared game validation, selection and scoreboard rendering."""

from datetime import datetime

from ...contracts import State
from ...ui import (
    BG,
    CYAN,
    GREEN,
    MUTED,
    PANEL,
    PANEL2,
    WHITE,
    YELLOW,
    Image,
    ImageDraw,
    fit_text,
    font,
    header,
    rounded,
)


def validate_scores(source, data):
    games = data[source]
    if not isinstance(games, list) or len(games) > 64:
        raise ValueError("schedule size")
    for game in games:
        if not datetime.fromisoformat(game["start"]).tzinfo:
            raise ValueError("schedule time")
        if type(game["id"]) is not int or game["phase"] not in (
            "live",
            "scheduled",
            "final",
            "inactive",
        ):
            raise ValueError("game identity or phase")
        if not isinstance(game["status"], str) or not game["status"].strip():
            raise ValueError("status")
        for side in ("away", "home"):
            team = game[side]
            if (
                type(team["id"]) is not int
                or not isinstance(team["name"], str)
                or not team["name"].strip()
            ):
                raise ValueError("team")
            score = team["score"]
            if score is not None and (type(score) is not int or score < 0):
                raise ValueError("score")


def involves(game, team):
    return team in (game["away"]["id"], game["home"]["id"])


def select_games(games, ids, now):
    """Rank live, today's games, upcoming games and most recent results."""

    def rank(game):
        start = datetime.fromisoformat(game["start"]).astimezone(now.tzinfo)
        if game["phase"] == "live":
            return 0, start.timestamp()
        if start.date() == now.date():
            if game["phase"] == "scheduled":
                return 1, start.timestamp()
            return 2, -start.timestamp()
        if start > now:
            return 3, start.timestamp()
        return 4, -start.timestamp()

    ranked = sorted(games, key=rank)
    if len(ids) == 1:
        matches = {g["id"]: g for g in ranked if involves(g, ids[0])}
        cards = list(matches.values())[:3]
        latest = next((g for g in matches.values() if g["phase"] == "final"), None)
        if latest and latest not in cards and cards[-1]["phase"] == "scheduled":
            cards[-1] = latest
        return cards

    cards = {}
    for team in ids:
        for game in ranked:
            if involves(game, team):
                cards[game["id"]] = game
                break
    return list(cards.values())


class Scoreboard:
    def __init__(self, options):
        self.ids = options["team_ids"]
        self.league = options["league"]
        self.source = self.league.lower() + "_games"

    def sources(self, view):
        return (self.source,)

    def state(self, view, data, now, slide):
        return State()

    def render(self, view, data, now):
        img = Image.new("RGB", (480, 320), BG)
        d = ImageDraw.Draw(img)
        header(
            d, {"location_name": f"{self.league} scoreboard"}, "Favorite teams", "", now
        )
        cards = select_games(data.get(self.source, []), self.ids, now)
        if not cards:
            message = (
                "No games in this window"
                if self.source in data
                else "Schedule unavailable"
            )
            d.text((240, 169), message, font=font(18, True), anchor="mm", fill=MUTED)
        for i, game in enumerate(cards):
            y = 69 + i * 76
            rounded(d, (18, y, 462, y + 68), 11, PANEL if i % 2 == 0 else PANEL2)
            for j, side in enumerate(("away", "home")):
                team = game[side]
                color = WHITE if team["id"] in self.ids else MUTED
                row = y + 20 + 28 * j
                d.text(
                    (32, row),
                    fit_text(d, team["name"], font(15, True), 214),
                    anchor="lm",
                    font=font(15, True),
                    fill=color,
                )
                score = team["score"]
                if game["phase"] != "scheduled":
                    d.text(
                        (282, row),
                        str(score) if score is not None else "–",
                        anchor="rm",
                        font=font(19, True),
                        fill=WHITE,
                    )
            d.line((298, y + 11, 298, y + 57), fill=(49, 66, 88))
            start = datetime.fromisoformat(game["start"]).astimezone(now.tzinfo)
            phase = game["phase"]
            label = (
                start.strftime("%-I:%M %p") if phase == "scheduled" else game["status"]
            )
            if game.get("time_tbd") and phase == "scheduled":
                label = "Time TBD"
            tint = {"live": GREEN, "inactive": YELLOW}.get(phase, CYAN)
            d.text(
                (380, y + 22),
                fit_text(d, label, font(14, True), 146),
                anchor="mm",
                font=font(14, True),
                fill=tint,
            )
            d.text(
                (380, y + 47),
                start.strftime("%a, %b %-d"),
                anchor="mm",
                font=font(12),
                fill=MUTED,
            )
        d.text(
            (18, 300), f"{self.league}  /  AWAY · HOME", fill=MUTED, font=font(10, True)
        )
        if data.get("fetched_at"):
            updated = datetime.fromisoformat(data["fetched_at"]).astimezone(now.tzinfo)
            d.text(
                (442, 300),
                updated.strftime("Updated %-I:%M %p"),
                anchor="ra",
                fill=MUTED,
                font=font(10),
            )
        return img
