import math, os
from datetime import datetime
from functools import lru_cache
from zoneinfo import ZoneInfo
from PIL import Image, ImageDraw, ImageFont

BG = (10, 16, 28)
PANEL = (20, 30, 47)
PANEL2 = (25, 38, 58)
WHITE = (239, 245, 252)
MUTED = (151, 169, 190)
CYAN = (79, 205, 235)
YELLOW = (255, 199, 92)
GREEN = (112, 218, 166)
RED = (255, 112, 112)


def c_to_f(value):
    return None if value is None else round(value * 9 / 5 + 32)


@lru_cache(maxsize=64)
def font(size, bold=False):
    candidates = [
        (
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
            if bold
            else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        ),
        (
            "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf"
            if bold
            else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"
        ),
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def fit_text(draw, text, fnt, max_width):
    text = str(text)
    while text and draw.textbbox((0, 0), text, font=fnt)[2] > max_width:
        text = text[:-2] + "…" if len(text) > 2 else text[:-1]
    return text


def rounded(draw, box, radius=12, fill=PANEL, outline=None):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=1)


def temp_text(value):
    return "--°" if value is None else f"{round(value)}°"


def parse_iso(value):
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return None


def local_time(value, tz):
    dt = parse_iso(value)
    if not dt:
        return "--"
    try:
        dt = dt.astimezone(ZoneInfo(tz))
    except Exception:
        pass
    return dt.strftime("%-I %p")


def condition_icon(draw, cx, cy, description, scale=1.0):
    text = (description or "").lower()
    r = int(13 * scale)
    if any(w in text for w in ("thunder", "storm")):
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=YELLOW)
        draw.line(
            (
                cx + 2,
                cy,
                cx - 4,
                cy + 12 * scale,
                cx + 3,
                cy + 12 * scale,
                cx - 2,
                cy + 23 * scale,
            ),
            fill=YELLOW,
            width=max(2, int(3 * scale)),
        )
    elif any(w in text for w in ("rain", "shower", "drizzle")):
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=MUTED)
        for dx in (-7, 2, 10):
            draw.line(
                (cx + dx, cy + 10 * scale, cx + dx - 4, cy + 18 * scale),
                fill=CYAN,
                width=max(2, int(2 * scale)),
            )
    elif any(w in text for w in ("snow", "flurr")):
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(205, 225, 245))
        for dx in (-7, 2, 10):
            draw.line(
                (cx + dx, cy + 10 * scale, cx + dx - 2, cy + 18 * scale),
                fill=WHITE,
                width=max(2, int(2 * scale)),
            )
    elif any(w in text for w in ("cloud", "overcast", "fog", "mist")):
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=MUTED)
        draw.ellipse((cx - r // 2, cy - r - 4, cx + r + 5, cy + r), fill=MUTED)
        draw.rounded_rectangle(
            (cx - r - 4, cy, cx + r + 7, cy + r), radius=r // 2, fill=MUTED
        )
    else:
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=YELLOW)
        for a in range(0, 360, 45):
            x1 = cx + math.cos(math.radians(a)) * (r + 4)
            y1 = cy + math.sin(math.radians(a)) * (r + 4)
            x2 = cx + math.cos(math.radians(a)) * (r + 9)
            y2 = cy + math.sin(math.radians(a)) * (r + 9)
            draw.line((x1, y1, x2, y2), fill=YELLOW, width=max(2, int(2 * scale)))


def header(draw, cfg, page, pages, now):
    draw.text((18, 12), cfg["location_name"], font=font(17, True), fill=WHITE)
    stamp = now.strftime("%a %b %-d  •  %-I:%M %p")
    tw = draw.textbbox((0, 0), stamp, font=font(11))[2]
    draw.text((462 - tw, 17), stamp, font=font(11), fill=MUTED)
    draw.line((18, 42, 462, 42), fill=(49, 66, 88), width=1)
    draw.text((18, 48), page.upper(), font=font(10, True), fill=CYAN)
    draw.text((414, 48), f"{pages}", font=font(10), fill=MUTED)


def footer(draw, fetched, zone=None):
    label = "NATIONAL WEATHER SERVICE"
    draw.text((18, 301), label, font=font(9, True), fill=(102, 125, 151))
    if fetched:
        dt = parse_iso(fetched)
        age = dt.astimezone(zone).strftime("%-I:%M %p") if dt else ""
        draw.text((340, 301), f"Updated {age}", font=font(9), fill=(102, 125, 151))


def deck_dots(draw, index, count):
    """Keep the original four-dot row centered at the same position."""
    # Leave room for the weather source and stale label on larger decks.
    if count > 16:
        # Up to 50 positions with all standings and all eight news feeds.
        columns = (count + 1) // 2
        spacing = min(9, 115 // (columns - 1))
        size = min(5, spacing - 1)
        for i in range(count):
            row, col = divmod(i, columns)
            x = 235 - (columns - 1) * spacing // 2 + col * spacing
            y = 301 + row * 8
            draw.ellipse(
                (x, y, x + size - 1, y + size - 1),
                fill=CYAN if i == index else (65, 82, 105),
            )
        return
    spacing = min(12, 110 // max(1, count - 1))
    span = (count - 1) * spacing
    left = min(243 - span // 2, 291 - span)
    for i in range(count):
        x = left + i * spacing
        draw.ellipse((x, 304, x + 5, 309), fill=CYAN if i == index else (65, 82, 105))


def alert_icon(draw, color):
    """Draw a small warning triangle clear of the footer timestamp and dots."""
    draw.polygon([(460, 296), (471, 314), (449, 314)], fill=color)
    draw.rectangle((459, 302, 461, 308), fill=BG)
    draw.rectangle((459, 310, 461, 312), fill=BG)
