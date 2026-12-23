"""One standings table per selection, backed by a single snapshot per league."""

import time
from datetime import datetime
from fractions import Fraction

from ...contracts import State
from ...http import JsonClient
from ...ui import (
    BG,
    CYAN,
    MUTED,
    PANEL,
    PANEL2,
    WHITE,
    Image,
    ImageDraw,
    fit_text,
    font,
    header,
    rounded,
)

ORIGIN = "https://site.api.espn.com"
PATHS = {"NFL": "football/nfl", "MLB": "baseball/mlb"}
CONFERENCES = {"NFL": ("AFC", "NFC"), "MLB": ("AL", "NL")}
# The feed groups teams by conference. Keep division membership explicit.
DIVISIONS = {
    "AFC East": "BUF MIA NE NYJ",
    "AFC North": "BAL CIN CLE PIT",
    "AFC South": "HOU IND JAX TEN",
    "AFC West": "DEN KC LAC LV",
    "NFC East": "DAL NYG PHI WSH",
    "NFC North": "CHI DET GB MIN",
    "NFC South": "ATL CAR NO TB",
    "NFC West": "ARI LAR SEA SF",
    "AL East": "BAL BOS NYY TB TOR",
    "AL Central": "CHW CLE DET KC MIN",
    "AL West": "ATH HOU LAA SEA TEX",
    "NL East": "ATL MIA NYM PHI WSH",
    "NL Central": "CHC CIN MIL PIT STL",
    "NL West": "ARI COL LAD SD SF",
}
GROUPS = {}
for league, conferences in CONFERENCES.items():
    GROUPS[league] = (league, set())
    for conference in conferences:
        GROUPS[conference] = (league, set())
        for division, codes in DIVISIONS.items():
            if division.split()[0] == conference:
                GROUPS[division] = (league, set(codes.split()))
                GROUPS[conference][1].update(codes.split())
                GROUPS[league][1].update(codes.split())


def source_for(league):
    return "standings_" + league.lower()


def normalize(response, league):
    seasons = set()
    teams = []
    for child in response["children"]:
        table = child["standings"]
        seasons.add(table["season"])
        if child["abbreviation"] not in CONFERENCES[league] or table["seasonType"] != 2:
            raise ValueError("unexpected standings group or season type")
        for entry in table["entries"]:
            team = entry["team"]
            code = team["abbreviation"]
            if code not in GROUPS[child["abbreviation"]][1]:
                raise ValueError("unexpected standings team")
            stats = {s["name"]: s.get("value") for s in entry["stats"]}

            def number(key):
                value = stats[key]
                if type(value) not in (int, float) or int(value) != value:
                    raise ValueError("invalid standing")
                return int(value)

            teams.append(
                dict(
                    code=code,
                    name=team["displayName"],
                    wins=number("wins"),
                    losses=number("losses"),
                    ties=number("ties") if league == "NFL" else 0,
                    diff=number("pointDifferential"),
                )
            )
    if len(seasons) != 1:
        raise ValueError("inconsistent seasons")
    return dict(season=seasons.pop(), teams=teams)


class StandingsProvider:
    def __init__(self, demo):
        self.client = None if demo else JsonClient(ORIGIN)

    def fetch(self, source, now):
        league = source.removeprefix("standings_").upper()
        if self.client is None:
            return {source: demo_table(league)}
        self.client.deadline = time.monotonic() + 25
        response = self.client.get(
            f"{ORIGIN}/apis/v2/sports/{PATHS[league]}/standings",
            params={"type": 2},
            allow_redirects=False,
        )
        return {source: normalize(response, league)}


def demo_table(league):
    names = (
        {
            "BAL": "Baltimore Ravens",
            "BUF": "Buffalo Bills",
            "CIN": "Cincinnati Bengals",
            "CLE": "Cleveland Browns",
            "DEN": "Denver Broncos",
            "HOU": "Houston Texans",
            "IND": "Indianapolis Colts",
            "JAX": "Jacksonville Jaguars",
            "KC": "Kansas City Chiefs",
            "LAC": "Los Angeles Chargers",
            "LV": "Las Vegas Raiders",
            "MIA": "Miami Dolphins",
            "NE": "New England Patriots",
            "NYJ": "New York Jets",
            "PIT": "Pittsburgh Steelers",
            "TEN": "Tennessee Titans",
            "ARI": "Arizona Cardinals",
            "ATL": "Atlanta Falcons",
            "CAR": "Carolina Panthers",
            "DAL": "Dallas Cowboys",
            "LAR": "Los Angeles Rams",
            "NO": "New Orleans Saints",
            "NYG": "New York Giants",
            "PHI": "Philadelphia Eagles",
            "SEA": "Seattle Seahawks",
            "SF": "San Francisco 49ers",
            "TB": "Tampa Bay Buccaneers",
            "WSH": "Washington Commanders",
            "GB": "Green Bay Packers",
            "CHI": "Chicago Bears",
            "MIN": "Minnesota Vikings",
            "DET": "Detroit Lions",
        }
        if league == "NFL"
        else {
            "ARI": "Arizona Diamondbacks",
            "ATH": "Athletics",
            "ATL": "Atlanta Braves",
            "BAL": "Baltimore Orioles",
            "BOS": "Boston Red Sox",
            "CHW": "Chicago White Sox",
            "CLE": "Cleveland Guardians",
            "COL": "Colorado Rockies",
            "DET": "Detroit Tigers",
            "HOU": "Houston Astros",
            "KC": "Kansas City Royals",
            "LAA": "Los Angeles Angels",
            "LAD": "Los Angeles Dodgers",
            "MIA": "Miami Marlins",
            "MIN": "Minnesota Twins",
            "NYM": "New York Mets",
            "NYY": "New York Yankees",
            "PHI": "Philadelphia Phillies",
            "SD": "San Diego Padres",
            "SEA": "Seattle Mariners",
            "SF": "San Francisco Giants",
            "TB": "Tampa Bay Rays",
            "TEX": "Texas Rangers",
            "TOR": "Toronto Blue Jays",
            "WSH": "Washington Nationals",
            "MIL": "Milwaukee Brewers",
            "CHC": "Chicago Cubs",
            "STL": "St. Louis Cardinals",
            "CIN": "Cincinnati Reds",
            "PIT": "Pittsburgh Pirates",
        }
    )
    teams = []
    for i, code in enumerate(sorted(GROUPS[league][1])):
        played = 14 if league == "NFL" else 162
        wins = 3 + (7 * i + 2) % 10 if league == "NFL" else 60 + (13 * i) % 42
        ties = int(league == "NFL" and i % 7 == 0)
        teams.append(
            dict(
                code=code,
                name=names[code],
                wins=wins,
                losses=played - wins - ties,
                ties=ties,
                diff=(2 * wins - played) * 8 + i,
            )
        )
    return dict(season=2026, teams=teams, demo=True)


def percentage(team):
    w, l, t = team["wins"], team["losses"], team["ties"]
    return Fraction(2 * w + t, 2 * max(1, w + l + t))


class Standings:
    def __init__(self, options):
        self.show_all = options.get("show_all", False)
        self.groups = [g for g in options["groups"] if g.get("enabled", True)]

    def sources(self, view):
        return tuple(
            dict.fromkeys(source_for(GROUPS[g["group"]][0]) for g in self.groups)
        )

    def pages(self, slide):
        for settings in self.groups:
            group = settings["group"]
            key = "sports.standings." + group.lower().replace(" ", "-")
            league, members = GROUPS[group]
            pages = (
                (len(members) + 7) // 8
                if settings.get("show_all", self.show_all)
                else 1
            )
            for page in range(pages):
                yield dict(
                    slide,
                    id=key if not page else f"{key}-{page+1}",
                    group=group,
                    offset=8 * page,
                    duration_seconds=settings.get(
                        "duration_seconds", slide["duration_seconds"]
                    ),
                ), (source_for(league),)

    @staticmethod
    def validate(source, data):
        league = source.removeprefix("standings_").upper()
        table = data[source]
        teams = table["teams"]
        expected = GROUPS[league][1]
        if (
            type(table["season"]) is not int
            or not 1900 <= table["season"] <= 9999
            or not isinstance(teams, list)
            or len(teams) != len(expected)
            or {r["code"] for r in teams} != expected
        ):
            raise ValueError("incomplete standings")
        for r in teams:
            if (
                not isinstance(r["name"], str)
                or not r["name"].strip()
                or len(r["name"]) > 80
                or any(
                    type(r[k]) is not int or not 0 <= r[k] <= 999
                    for k in ("wins", "losses", "ties")
                )
                or type(r["diff"]) is not int
                or abs(r["diff"]) > 9999
            ):
                raise ValueError("invalid standings row")

    def state(self, view, data, now, slide):
        group = slide["group"]
        league, members = GROUPS[group]
        table = data.get(source_for(league))
        offset = slide["offset"]
        data.update(group=group, league=league, offset=offset, total=len(members))
        if table:
            data["season"] = table["season"]
            data["demo"] = table.get("demo", False)
            data["rows"] = sorted(
                (r for r in table["teams"] if r["code"] in members),
                key=percentage,
                reverse=True,
            )[offset : offset + 8]
        return State()

    def render(self, view, data, now):
        img = Image.new("RGB", (480, 320), BG)
        d = ImageDraw.Draw(img)
        rows = data.get("rows", [])
        group = data["group"]
        nfl = data["league"] == "NFL"
        season = data.get("season", "")
        first = data["offset"] + 1
        last = min(first + 7, data["total"])
        scope = (
            f"Ranks {first}–{last} of {data['total']}"
            if data["total"] > 8
            else "Division"
        )
        header(
            d,
            {"location_name": group + " standings"},
            f"{season}  /  Regular season  ·  {scope}",
            "",
            now,
        )
        if not rows:
            d.text(
                (240, 166),
                "Standings unavailable",
                anchor="mm",
                font=font(18, True),
                fill=MUTED,
            )
        else:
            self.table(d, rows, nfl, data["offset"])
        d.text(
            (18, 300),
            "DEMO  /  SAMPLE DATA" if data.get("demo") else "ESPN  /  WIN PCT",
            font=font(10, True),
            fill=MUTED,
        )
        if data.get("fetched_at"):
            stamp = datetime.fromisoformat(data["fetched_at"]).astimezone(now.tzinfo)
            d.text(
                (442, 300),
                stamp.strftime("Updated %-I:%M %p"),
                anchor="ra",
                font=font(10),
                fill=MUTED,
            )
        return img

    @staticmethod
    def table(d, rows, nfl, offset):
        for x, text in [
            (42, "TEAM"),
            (313, "W-L-T" if nfl else "W-L"),
            (381, "PCT"),
            (448, "DIFF"),
        ]:
            d.text(
                (x, 77),
                text,
                font=font(10, True),
                anchor="lm" if x == 42 else "rm",
                fill=MUTED,
            )
        pitch = 208 // len(rows)
        for i, r in enumerate(rows):
            y = 90 + i * pitch
            rounded(d, (16, y, 464, y + pitch - 3), 6, PANEL if i % 2 == 0 else PANEL2)
            cy = y + (pitch - 3) // 2
            size = 14 if len(rows) > 5 else 15
            while size > 12 and d.textlength(r["name"], font=font(size, True)) > 199:
                size -= 1
            face = font(size, True)
            d.text(
                (37, cy),
                str(offset + i + 1),
                font=font(11, True),
                anchor="rm",
                fill=MUTED,
            )
            d.text(
                (43, cy),
                fit_text(d, r["name"], face, 199),
                font=face,
                anchor="lm",
                fill=WHITE,
            )
            pct = f"{float(percentage(r)):.3f}".lstrip("0")
            for x, text, color in [
                (313, record(r, nfl), CYAN),
                (381, pct, WHITE),
                (448, f'{r["diff"]:+d}', MUTED),
            ]:
                d.text((x, cy), text, font=font(14, True), anchor="rm", fill=color)


def record(team, nfl):
    return f'{team["wins"]}-{team["losses"]}' + (f'-{team["ties"]}' if nfl else "")
