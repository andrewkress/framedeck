"""A conditional view of the scoreboards' shared snapshots."""

from datetime import datetime

from ...contracts import State
from ...ui import (
    BG,
    CYAN,
    GREEN,
    MUTED,
    PANEL,
    WHITE,
    Image,
    ImageDraw,
    fit_text,
    font,
    rounded,
)


class LiveGames:
    def __init__(self, leagues):
        self.leagues = {league.source: league for league in leagues}

    def sources(self, view):
        return tuple(self.leagues)

    def favorites(self, source, games):
        ids = self.leagues[source].ids
        for game in games:
            if any(game[side]["id"] in ids for side in ("away", "home")):
                yield game

    def near_game(self, source, games, now):
        for game in self.favorites(source, games):
            if game["phase"] == "live":
                return True
            if game["phase"] == "scheduled" and not game.get("time_tbd"):
                delta = (
                    datetime.fromisoformat(game["start"]).timestamp() - now.timestamp()
                )
                if -3600 <= delta <= 900:
                    return True
        return False

    def state(self, view, data, now, slide):
        matches = {}
        for source, league in self.leagues.items():
            if source in data.get("stale_sources", ()):
                continue
            for game in self.favorites(source, data.get(source, [])):
                if game["phase"] == "live":
                    matches[league.league, game["id"]] = (league, game)
        data["matches"] = list(matches.values())
        return State(visible=bool(matches))

    @staticmethod
    def single(d, league, game):
        rounded(d, (17, 49, 463, 281), 12, PANEL)
        d.text((33, 73), league.league, font=font(15, True), fill=CYAN, anchor="lm")
        status = game["status"].removeprefix("Live · ")
        face = font(18, True)
        d.text(
            (444, 73),
            fit_text(d, status, face, 299),
            font=face,
            fill=GREEN,
            anchor="rm",
        )
        d.line((33, 95, 446, 95), fill=(49, 66, 88))
        for i, side in enumerate(("away", "home")):
            team = game[side]
            color = WHITE if team["id"] in league.ids else MUTED
            center = 140 + i * 90
            face = font(24, True)
            score = str(team["score"]) if team["score"] is not None else "–"
            d.text(
                (33, center),
                fit_text(d, team["name"], face, 296),
                font=face,
                fill=color,
                anchor="lm",
            )
            d.text((444, center), score, font=font(48, True), fill=color, anchor="rm")

    def render(self, view, data, now):
        image = Image.new("RGB", (480, 320), BG)
        d = ImageDraw.Draw(image)
        d.ellipse((19, 20, 29, 30), fill=GREEN)
        d.text((39, 25), "Live now", font=font(19, True), fill=WHITE, anchor="lm")
        d.text(
            (462, 25),
            now.strftime("%a %b %-d  •  %-I:%M %p"),
            font=font(11),
            fill=MUTED,
            anchor="rm",
        )
        matches = data["matches"]
        count = len(matches)
        d.text((18, 300), "AWAY  /  HOME", font=font(10, True), fill=MUTED)
        if "updated" in data:
            d.text(
                (442, 300),
                data["updated"].strftime("Updated %-I:%M %p"),
                font=font(10),
                fill=MUTED,
                anchor="ra",
            )
        if count == 1:
            self.single(d, *matches[0])
            return image
        step = 240 // count
        row = (step - 8) // 2
        team_font = font({2: 18, 3: 15}.get(count, 12), True)
        score_font = font({2: 31, 3: 24}.get(count, 14), True)
        for i, (league, game) in enumerate(matches):
            y = 49 + step * i
            rounded(d, (17, y, 463, y + step - 8), min(12, row // 2), PANEL)
            mid = y + row
            d.line((319, y + 7, 319, y + step - 15), fill=(49, 66, 88))
            for j, side in enumerate(("away", "home")):
                team = game[side]
                center = y + row // 2 + j * row
                color = WHITE if team["id"] in league.ids else MUTED
                d.text(
                    (31, center),
                    fit_text(d, team["name"], team_font, 211),
                    font=team_font,
                    fill=color,
                    anchor="lm",
                )
                score = str(team["score"]) if team["score"] is not None else "–"
                d.text((305, center), score, font=score_font, fill=color, anchor="rm")
            d.text(
                (391, mid - min(16, row // 2)),
                league.league,
                font=font(11, True),
                fill=CYAN,
                anchor="mm",
            )
            status = game["status"].removeprefix("Live · ")
            face = font(16 if count <= 2 else 12, True)
            d.text(
                (391, mid + min(12, row // 2)),
                fit_text(d, status, face, 133),
                font=face,
                fill=GREEN,
                anchor="mm",
            )
        return image
