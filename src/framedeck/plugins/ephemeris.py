"""Approximate Sun and Moon positions for a local information display."""

from datetime import datetime, time, timedelta
from functools import lru_cache
from math import asin, atan2, cos, degrees, radians, sin

J2000 = 946728000  # 2000-01-01 12:00 UTC, ignoring the small TT correction


def solar_height(timestamp, latitude, longitude):
    """Sine of apparent altitude relative to the standard sunrise threshold.

    USNO approximate solar coordinates, with Greenwich mean sidereal time.
    """
    days = (timestamp - J2000) / 86400
    anomaly = radians((357.529 + 0.98560028 * days) % 360)
    mean = 280.459 + 0.98564736 * days
    ecliptic = radians(mean + 1.915 * sin(anomaly) + 0.020 * sin(2 * anomaly))
    tilt = radians(23.439 - 0.00000036 * days)
    ra = atan2(cos(tilt) * sin(ecliptic), cos(ecliptic))
    declination = asin(sin(tilt) * sin(ecliptic))
    angle = radians((280.46061837 + 360.98564736629 * days + longitude) % 360) - ra
    lat = radians(latitude)
    return (
        sin(lat) * sin(declination)
        + cos(lat) * cos(declination) * cos(angle)
        - sin(radians(-0.833))
    )


@lru_cache(maxsize=8)
def daylight(day, zone, latitude, longitude):
    """Find crossings within this civil day, including 23/25-hour days."""
    start = datetime.combine(day, time.min, zone).timestamp()
    end = datetime.combine(day + timedelta(days=1), time.min, zone).timestamp()

    def up(t):
        return solar_height(t, latitude, longitude) >= 0

    above = up(start)
    events = {}
    left = start
    lit_since = start if above else None
    seconds = 0
    while left < end:
        right = min(left + 120, end)
        if up(right) != above:
            low, high = left, right
            while high - low > 1:
                mid = (low + high) / 2
                if up(mid) == above:
                    low = mid
                else:
                    high = mid
            if above:
                seconds += high - lit_since
                lit_since = None
            else:
                lit_since = high
            events["sunset" if above else "sunrise"] = datetime.fromtimestamp(
                high, zone
            )
            above = not above
        left = right
    if lit_since is not None:
        seconds += end - lit_since
    return events.get("sunrise"), events.get("sunset"), round(seconds / 60)


def lunar_phase(instant):
    """Meeus, Astronomical Algorithms ch. 48, simplified phase angle.

    Return the angle from new Moon, illuminated fraction and phase name.
    """
    t = (instant.timestamp() - J2000) / (36525 * 86400)
    elongation = 297.8501921 + 445267.1114034 * t - 0.0018819 * t * t
    solar = radians(357.5291092 + 35999.0502909 * t)
    lunar = radians(134.9633964 + 477198.8675055 * t + 0.0087414 * t * t)
    d = radians(elongation)
    angle = (
        elongation
        + 6.289 * sin(lunar)
        - 2.100 * sin(solar)
        + 1.274 * sin(2 * d - lunar)
        + 0.658 * sin(2 * d)
        + 0.214 * sin(2 * lunar)
        + 0.110 * sin(d)
    ) % 360
    fraction = (1 - cos(radians(angle))) / 2
    quarter = round(angle / 90)
    if abs(angle - quarter * 90) <= 6:
        label = ("New moon", "First quarter", "Full moon", "Last quarter")[quarter % 4]
    else:
        label = (
            "Waxing crescent",
            "Waxing gibbous",
            "Waning gibbous",
            "Waning crescent",
        )[int(angle // 90)]
    return angle, fraction, label
