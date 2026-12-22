"""Local sky calculations and optional NOAA SWPC planetary Kp estimates."""

import json
import time
from datetime import datetime, timezone, timedelta
from functools import lru_cache
from math import cos, radians, sqrt
from pathlib import Path

from ..contracts import State
from ..http import JsonClient
from ..ui import (
    BG,
    CYAN,
    MUTED,
    PANEL,
    PANEL2,
    WHITE,
    YELLOW,
    Image,
    ImageDraw,
    font,
    header,
    rounded,
    fit_text,
)
from .ephemeris import daylight, lunar_phase

ORIGIN = "https://services.swpc.noaa.gov"


def latest_kp(rows, now):
    latest = None
    for row in rows:
        try:
            stamp = datetime.fromisoformat(row["time_tag"])
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            kp = row["estimated_kp"]
            if type(kp) not in (float, int) or not 0 <= kp <= 9 or stamp > now:
                continue
            if latest is None or stamp.timestamp() > latest["as_of"]:
                latest = {"value": kp, "as_of": stamp.timestamp()}
        except (TypeError, KeyError, ValueError, OverflowError):
            continue
    if latest is None:
        raise ValueError("No valid Kp estimate")
    return latest


class SpaceWeather:
    def __init__(self, demo):
        self.client = None if demo else JsonClient(ORIGIN)
        if demo:
            self.fixture = json.loads(
                Path(__file__)
                .resolve()
                .parents[1]
                .joinpath("astronomy.json")
                .read_text()
            )

    @staticmethod
    def validate(source, data):
        item = data[source]
        if type(item["value"]) not in (int, float) or not 0 <= item["value"] <= 9:
            raise ValueError("invalid Kp")
        if (
            type(item["as_of"]) not in (int, float)
            or not 0 < item["as_of"] < 4102444800
        ):
            raise ValueError("invalid observation time")

    def fetch(self, source, now):
        if self.client is None:
            rows = self.fixture
        else:
            self.client.deadline = time.monotonic() + 25
            rows = self.client.get(ORIGIN + "/json/planetary_k_index_1m.json")
        return {source: latest_kp(rows, now)}


@lru_cache(maxsize=4)
def moon_disk(angle):
    """Draw the projected terminator on a sphere at 3x resolution."""
    size = 264
    r = size // 2 - 2
    image = Image.new("RGB", (size, size), PANEL)
    d = ImageDraw.Draw(image)
    centre = size // 2
    for y in range(-r, r + 1):
        edge = sqrt(r * r - y * y)
        x0, x1 = centre - edge, centre + edge
        row = centre + y
        d.line((x0, row, x1, row), fill=(53, 71, 96))
        if angle < 180:
            x0 = centre + edge * cos(radians(angle))
        else:
            x1 = centre - edge * cos(radians(angle))
        if x1 - x0 >= 1:
            d.line((x0, row, x1, row), fill=(241, 234, 209))
    d.ellipse((2, 2, size - 2, size - 2), outline=(123, 141, 162), width=2)
    return image.resize((88, 88), Image.Resampling.LANCZOS)


def daylight_label(rise, setting, minutes):
    if not rise and not setting:
        return "Polar day" if minutes else "Polar night"
    return f"{minutes//60}h {minutes%60:02d}m daylight"


def clock_label(instant):
    if instant is None:
        return "No event"
    return (instant + timedelta(seconds=30)).strftime("%-I:%M %p")


class Astronomy:
    def __init__(self, options):
        self.latitude = options["latitude"]
        self.longitude = options["longitude"]
        self.label = options["location_name"]
        kp = options.get("space_weather", {})
        self.space_weather = kp.get("enabled", True)
        self.max_age = kp.get("max_age_minutes", 15) * 60

    def sources(self, view):
        return ("planetary_kp",) if self.space_weather else ()

    def state(self, view, data, now, slide):
        return State()

    def kp_label(self, data, now):
        item = data.get("planetary_kp")
        if not item:
            return "Unavailable", MUTED, "Awaiting NOAA"
        stamp = datetime.fromtimestamp(item["as_of"], now.tzinfo)
        age = now.timestamp() - item["as_of"]
        stale = data.get("stale") or age < 0 or age >= self.max_age
        label = stamp.strftime(
            "%-I:%M %p" if stamp.date() == now.date() else "%b %-d  %-I:%M %p"
        )
        if stale:
            return "Stale", YELLOW, label
        return f"Kp {item['value']:.2f}", CYAN, label

    def render(self, view, data, now):
        image = Image.new("RGB", (480, 320), BG)
        d = ImageDraw.Draw(image)
        rise, setting, minutes = daylight(
            now.date(), now.tzinfo, self.latitude, self.longitude
        )
        angle, fraction, phase = lunar_phase(now)
        header(
            d,
            {"location_name": "Astronomy"},
            fit_text(d, self.label.upper(), font(10, True), 240),
            "",
            now,
        )
        d.text(
            (462, 48),
            daylight_label(rise, setting, minutes),
            anchor="ra",
            font=font(11, True),
            fill=YELLOW,
        )
        for i, (title, instant) in enumerate([("SUNRISE", rise), ("SUNSET", setting)]):
            left = 18 + 226 * i
            rounded(d, (left, 69, left + 218, 147), 12, PANEL2)
            x = left + 35
            color = YELLOW if not i else (255, 153, 104)
            d.pieslice((x - 13, 100, x + 13, 126), 180, 360, fill=color)
            for offset, width in [(0, 19), (5, 13), (10, 7)]:
                d.line(
                    (x - width, 115 + offset, x + width, 115 + offset),
                    fill=color,
                    width=2,
                )
            dy = -1 if not i else 1
            d.line((x, 87, x, 98), fill=color, width=2)
            d.line((x - 4, 92, x, 92 + dy * 5, x + 4, 92), fill=color, width=2)
            d.text((left + 69, 82), title, font=font(11, True), fill=MUTED)
            d.text(
                (left + 68, 101), clock_label(instant), font=font(24, True), fill=WHITE
            )
        rounded(d, (18, 157, 462, 270 if self.space_weather else 295), 14, PANEL)
        cy = 213 if self.space_weather else 226
        # Conventional hemisphere orientation, not a local sky position angle.
        orientation = angle if self.latitude >= 0 else -angle
        image.paste(moon_disk(round(orientation) % 360), (36, cy - 44))
        d.text((145, cy - 39), "MOON PHASE", font=font(10, True), fill=CYAN)
        d.text((144, cy - 21), phase, font=font(23, True), fill=WHITE)
        d.text((145, cy + 15), f"{fraction:.0%} illuminated", font=font(14), fill=MUTED)
        if self.space_weather:
            value, color, stamp = self.kp_label(data, now)
            d.text(
                (18, 291),
                "NOAA SWPC   /   EST. PLANETARY KP",
                font=font(10, True),
                fill=MUTED,
            )
            d.text((215, 286), value, font=font(16, True), fill=color)
            d.text((462, 290), stamp, font=font(11), anchor="ra", fill=MUTED)
        return image
