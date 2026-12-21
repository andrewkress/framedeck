#!/usr/bin/env python3
"""
Waveshare 3.5A NWS weather dashboard.
Renders with Pillow and writes directly to a Linux framebuffer (no X11/Wayland).
"""
from __future__ import annotations

import argparse
import json
import logging
import math
import mmap
import os
import struct
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

import requests
from PIL import Image, ImageDraw, ImageFont

APP_DIR = Path(__file__).resolve().parent
CONFIG_PATH = APP_DIR / "config.json"
CACHE_PATH = APP_DIR / "weather-cache.json"
LOG = logging.getLogger("weather-dashboard")

API = "https://api.weather.gov"
HEADERS = {
    "User-Agent": "WavesharePiWeather/1.0 (configure-your-contact-in-config.json)",
    "Accept": "application/geo+json",
}
REFRESH_SECONDS = 600
SLIDE_SECONDS = 18
BG = (10, 16, 28)
PANEL = (20, 30, 47)
PANEL2 = (25, 38, 58)
WHITE = (239, 245, 252)
MUTED = (151, 169, 190)
CYAN = (79, 205, 235)
YELLOW = (255, 199, 92)
GREEN = (112, 218, 166)
RED = (255, 112, 112)


def load_config():
    if not CONFIG_PATH.exists():
        raise RuntimeError(f"Missing {CONFIG_PATH}; copy config.example.json to config.json")
    cfg = json.loads(CONFIG_PATH.read_text())
    if cfg.get("latitude") is None or cfg.get("longitude") is None:
        raise RuntimeError("Set latitude and longitude in config.json before starting.")
    cfg.setdefault("location_name", "Local Weather")
    cfg.setdefault("timezone", "America/Chicago")
    cfg.setdefault("framebuffer", "/dev/fb0")
    cfg.setdefault("refresh_seconds", REFRESH_SECONDS)
    cfg.setdefault("slide_seconds", SLIDE_SECONDS)
    cfg.setdefault("user_agent", "WavesharePiWeather/1.0 (you@example.com)")
    return cfg


def get_json(session, url):
    response = session.get(url, timeout=15)
    response.raise_for_status()
    return response.json()


def c_to_f(value):
    return None if value is None else round(value * 9 / 5 + 32)


def value_with_unit(obj, unit=None):
    if not obj:
        return None
    value = obj.get("value")
    if value is None:
        return None
    unit_code = obj.get("unitCode", "")
    if unit == "F" or unit_code.endswith("degC"):
        return c_to_f(value) if unit_code.endswith("degC") else round(value)
    return value


def fetch_weather(cfg):
    session = requests.Session()
    session.headers.update(HEADERS)
    session.headers["User-Agent"] = cfg["user_agent"]
    lat, lon = float(cfg["latitude"]), float(cfg["longitude"])

    point = get_json(session, f"{API}/points/{lat:.4f},{lon:.4f}")
    props = point["properties"]
    hourly = get_json(session, props["forecastHourly"])["properties"].get("periods", [])
    daily = get_json(session, props["forecast"])["properties"].get("periods", [])
    alerts_url = f"{API}/alerts/active?{urlencode({'point': f'{lat:.4f},{lon:.4f}'})}"
    alerts = get_json(session, alerts_url).get("features", [])

    observation = {}
    station_name = "Nearby station"
    try:
        station_list = get_json(session, props["observationStations"]).get("features", [])
        for station in station_list[:6]:
            station_id = station.get("properties", {}).get("stationIdentifier")
            if not station_id:
                continue
            try:
                obs = get_json(session, f"{API}/stations/{station_id}/observations/latest")
                op = obs.get("properties", {})
                if op.get("temperature", {}).get("value") is not None:
                    observation = op
                    station_name = op.get("station", station_id) or station_id
                    break
            except requests.RequestException:
                continue
    except (requests.RequestException, KeyError, ValueError) as exc:
        LOG.warning("Could not retrieve station observation: %s", exc)

    return {
        "fetched_at": datetime.now().astimezone().isoformat(),
        "hourly": hourly[:36],
        "daily": daily[:10],
        "alerts": alerts,
        "observation": observation,
        "station_name": station_name,
        "timezone": props.get("timeZone", cfg.get("timezone", "America/Chicago")),
    }


def load_cached():
    try:
        return json.loads(CACHE_PATH.read_text())
    except (OSError, ValueError):
        return None


def save_cache(data):
    try:
        CACHE_PATH.write_text(json.dumps(data))
    except OSError as exc:
        LOG.warning("Unable to save cache: %s", exc)


def font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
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
        draw.ellipse((cx-r, cy-r, cx+r, cy+r), fill=YELLOW)
        draw.line((cx+2, cy, cx-4, cy+12*scale, cx+3, cy+12*scale, cx-2, cy+23*scale),
                  fill=YELLOW, width=max(2, int(3*scale)))
    elif any(w in text for w in ("rain", "shower", "drizzle")):
        draw.ellipse((cx-r, cy-r, cx+r, cy+r), fill=MUTED)
        for dx in (-7, 2, 10):
            draw.line((cx+dx, cy+10*scale, cx+dx-4, cy+18*scale), fill=CYAN, width=max(2, int(2*scale)))
    elif any(w in text for w in ("snow", "flurr")):
        draw.ellipse((cx-r, cy-r, cx+r, cy+r), fill=(205, 225, 245))
        for dx in (-7, 2, 10):
            draw.line((cx+dx, cy+10*scale, cx+dx-2, cy+18*scale), fill=WHITE, width=max(2, int(2*scale)))
    elif any(w in text for w in ("cloud", "overcast", "fog", "mist")):
        draw.ellipse((cx-r, cy-r, cx+r, cy+r), fill=MUTED)
        draw.ellipse((cx-r//2, cy-r-4, cx+r+5, cy+r), fill=MUTED)
        draw.rounded_rectangle((cx-r-4, cy, cx+r+7, cy+r), radius=r//2, fill=MUTED)
    else:
        draw.ellipse((cx-r, cy-r, cx+r, cy+r), fill=YELLOW)
        for a in range(0, 360, 45):
            x1 = cx + math.cos(math.radians(a)) * (r+4)
            y1 = cy + math.sin(math.radians(a)) * (r+4)
            x2 = cx + math.cos(math.radians(a)) * (r+9)
            y2 = cy + math.sin(math.radians(a)) * (r+9)
            draw.line((x1, y1, x2, y2), fill=YELLOW, width=max(2, int(2*scale)))


def header(draw, cfg, page, pages, now):
    draw.text((18, 12), cfg["location_name"], font=font(17, True), fill=WHITE)
    stamp = now.strftime("%a %b %-d  •  %-I:%M %p")
    tw = draw.textbbox((0, 0), stamp, font=font(11))[2]
    draw.text((462-tw, 17), stamp, font=font(11), fill=MUTED)
    draw.line((18, 42, 462, 42), fill=(49, 66, 88), width=1)
    draw.text((18, 48), page.upper(), font=font(10, True), fill=CYAN)
    draw.text((414, 48), f"{pages}", font=font(10), fill=MUTED)


def footer(draw, index, count, fetched):
    label = "NATIONAL WEATHER SERVICE"
    draw.text((18, 301), label, font=font(9, True), fill=(102, 125, 151))
    if fetched:
        dt = parse_iso(fetched)
        age = dt.astimezone().strftime("%-I:%M %p") if dt else ""
        draw.text((340, 301), f"Updated {age}", font=font(9), fill=(102, 125, 151))
    for i in range(count):
        x = 225 + i * 12
        draw.ellipse((x, 304, x+5, 309), fill=CYAN if i == index else (65, 82, 105))


def draw_current(img, data, cfg, now):
    d = ImageDraw.Draw(img)
    header(d, cfg, "Current conditions", "01 / 04", now)
    obs = data.get("observation") or {}
    hourly = data.get("hourly") or []
    current_period = hourly[0] if hourly else {}
    desc = obs.get("textDescription") or current_period.get("shortForecast", "Weather unavailable")
    temp_c = (obs.get("temperature") or {}).get("value")
    temp = c_to_f(temp_c) if temp_c is not None else current_period.get("temperature")
    feels_c = (obs.get("heatIndex") or {}).get("value")
    if feels_c is None:
        feels_c = (obs.get("windChill") or {}).get("value")
    feels = c_to_f(feels_c) if feels_c is not None else None
    humidity = (obs.get("relativeHumidity") or {}).get("value")
    wind = (obs.get("windSpeed") or {}).get("value")
    wind_dir = obs.get("windDirection", {}).get("value")
    if wind is None:
        wind = current_period.get("windSpeed", "").replace(" mph", "").split(" to ")[-1]
    else:
        # NWS station observations report wind speed in km/h.
        wind_unit = (obs.get("windSpeed") or {}).get("unitCode", "")
        if "km_h-1" in wind_unit:
            wind = float(wind) * 0.621371
    try:
        wind_text = f"{round(float(wind))} mph"
    except (TypeError, ValueError):
        wind_text = str(wind or "--")
    try:
        humidity_text = f"{round(float(humidity))}%"
    except (TypeError, ValueError):
        humidity_text = "--"
    rounded(d, (18, 70, 462, 215), 16, PANEL)
    condition_icon(d, 76, 125, desc, 1.8)
    d.text((130, 82), temp_text(temp), font=font(60, True), fill=WHITE)
    d.text((132, 151), fit_text(d, desc, font(15, True), 300), font=font(15, True), fill=CYAN)
    d.text((132, 178), f"Feels like {temp_text(feels)}" if feels is not None else f"Observed at {data.get('station_name','NWS station')}",
           font=font(11), fill=MUTED)
    cards = [
        ("WIND", wind_text, (CYAN)),
        ("DIRECTION", str(wind_dir) + "°" if wind_dir is not None else "--", WHITE),
        ("HUMIDITY", humidity_text, GREEN),
    ]
    for i, (label, value, color) in enumerate(cards):
        x = 18 + i * 151
        rounded(d, (x, 226, x+140, 286), 10, PANEL2)
        d.text((x+11, 236), label, font=font(9, True), fill=MUTED)
        d.text((x+11, 253), value, font=font(19, True), fill=color)
    footer(d, 0, 4, data.get("fetched_at"))


def draw_hourly(img, data, cfg, now):
    d = ImageDraw.Draw(img)
    header(d, cfg, "Hourly forecast", "02 / 04", now)
    periods = (data.get("hourly") or [])[:6]
    for i in range(6):
        x = 18 + i * 74
        rounded(d, (x, 76, x+66, 268), 10, PANEL if i % 2 == 0 else PANEL2)
        if i < len(periods):
            p = periods[i]
            label = "Now" if i == 0 else local_time(p.get("startTime"), data.get("timezone", cfg["timezone"]))
            d.text((x+8, 88), label, font=font(10, True), fill=WHITE)
            condition_icon(d, x+33, 137, p.get("shortForecast", ""), 0.8)
            d.text((x+7, 169), temp_text(p.get("temperature")), font=font(19, True), fill=WHITE)
            pop = (p.get("probabilityOfPrecipitation") or {}).get("value")
            d.text((x+8, 207), f"{pop}%" if pop is not None else "--", font=font(12, True), fill=CYAN)
            desc = fit_text(d, p.get("shortForecast", ""), font(8), 54)
            d.text((x+6, 238), desc, font=font(8), fill=MUTED)
    d.text((20, 277), "Time                 Temp             Precipitation chance", font=font(9), fill=MUTED)
    footer(d, 1, 4, data.get("fetched_at"))


def draw_daily(img, data, cfg, now):
    d = ImageDraw.Draw(img)
    header(d, cfg, "Daily forecast", "03 / 04", now)
    periods = data.get("daily") or []
    # NWS daily endpoint alternates daytime/nighttime. Pair them into one row.
    days = []
    for p in periods:
        if p.get("isDaytime"):
            days.append({"day": p, "night": None})
        elif days and days[-1]["night"] is None:
            days[-1]["night"] = p
    for i, item in enumerate(days[:4]):
        y = 78 + i * 52
        p, n = item["day"], item["night"]
        rounded(d, (18, y, 462, y+44), 9, PANEL if i % 2 == 0 else PANEL2)
        start = parse_iso(p.get("startTime"))
        dayname = start.astimezone(ZoneInfo(data.get("timezone", cfg["timezone"]))).strftime("%a") if start else p.get("name", "Day")
        d.text((30, y+13), dayname, font=font(13, True), fill=WHITE)
        condition_icon(d, 112, y+22, p.get("shortForecast", ""), 0.7)
        desc = fit_text(d, p.get("shortForecast", ""), font(10), 150)
        d.text((134, y+15), desc, font=font(10), fill=MUTED)
        hi = temp_text(p.get("temperature"))
        lo = temp_text(n.get("temperature")) if n else "--°"
        d.text((355, y+12), f"{hi} / {lo}", font=font(13, True), fill=WHITE)
    footer(d, 2, 4, data.get("fetched_at"))


def draw_alerts(img, data, cfg, now):
    d = ImageDraw.Draw(img)
    alerts = data.get("alerts") or []
    header(d, cfg, "NWS alerts", "04 / 04", now)
    if not alerts:
        rounded(d, (18, 84, 462, 263), 14, PANEL)
        d.ellipse((205, 112, 255, 162), outline=GREEN, width=4)
        d.line((218, 137, 231, 150, 245, 126), fill=GREEN, width=4)
        d.text((142, 180), "No active alerts", font=font(20, True), fill=WHITE)
        d.text((118, 215), "No NWS alerts for this location", font=font(11), fill=MUTED)
    else:
        for i, feature in enumerate(alerts[:3]):
            p = feature.get("properties", {})
            y = 76 + i * 68
            sev = (p.get("severity") or "Unknown").lower()
            color = RED if sev in ("extreme", "severe") else YELLOW if sev == "moderate" else CYAN
            rounded(d, (18, y, 462, y+59), 10, PANEL)
            d.rounded_rectangle((18, y, 24, y+59), radius=3, fill=color)
            headline = fit_text(d, p.get("headline") or p.get("event", "Weather alert"), font(12, True), 410)
            d.text((35, y+9), headline, font=font(12, True), fill=WHITE)
            detail = f"{p.get('event','Alert')}  •  {p.get('severity','Unknown')} severity"
            d.text((35, y+32), fit_text(d, detail, font(9), 405), font=font(9), fill=MUTED)
        if len(alerts) > 3:
            d.text((24, 284), f"+ {len(alerts)-3} more active alerts", font=font(10, True), fill=YELLOW)
    footer(d, 3, 4, data.get("fetched_at"))


def render(data, cfg, page, now):
    img = Image.new("RGB", (480, 320), BG)
    (draw_current, draw_hourly, draw_daily, draw_alerts)[page](img, data, cfg, now)
    return img


# Linux framebuffer ioctl structures/constants.
FBIOGET_VSCREENINFO = 0x4600
FBIOGET_FSCREENINFO = 0x4602


class FbBitfield(struct.Struct):
    pass


import ctypes


class Bitfield(ctypes.Structure):
    _fields_ = [("offset", ctypes.c_uint32), ("length", ctypes.c_uint32), ("msb_right", ctypes.c_uint32)]


class VarScreenInfo(ctypes.Structure):
    _fields_ = [
        ("xres", ctypes.c_uint32), ("yres", ctypes.c_uint32),
        ("xres_virtual", ctypes.c_uint32), ("yres_virtual", ctypes.c_uint32),
        ("xoffset", ctypes.c_uint32), ("yoffset", ctypes.c_uint32),
        ("bits_per_pixel", ctypes.c_uint32), ("grayscale", ctypes.c_uint32),
        ("red", Bitfield), ("green", Bitfield), ("blue", Bitfield), ("transp", Bitfield),
        ("nonstd", ctypes.c_uint32), ("activate", ctypes.c_uint32),
        ("height", ctypes.c_uint32), ("width", ctypes.c_uint32),
        ("accel_flags", ctypes.c_uint32), ("pixclock", ctypes.c_uint32),
        ("left_margin", ctypes.c_uint32), ("right_margin", ctypes.c_uint32),
        ("upper_margin", ctypes.c_uint32), ("lower_margin", ctypes.c_uint32),
        ("hsync_len", ctypes.c_uint32), ("vsync_len", ctypes.c_uint32),
        ("sync", ctypes.c_uint32), ("vmode", ctypes.c_uint32),
        ("rotate", ctypes.c_uint32), ("colorspace", ctypes.c_uint32),
        ("reserved", ctypes.c_uint32 * 4),
    ]


class FixScreenInfo(ctypes.Structure):
    _fields_ = [
        ("id", ctypes.c_char * 16), ("smem_start", ctypes.c_ulong),
        ("smem_len", ctypes.c_uint32), ("type", ctypes.c_uint32),
        ("type_aux", ctypes.c_uint32), ("visual", ctypes.c_uint32),
        ("xpanstep", ctypes.c_uint16), ("ypanstep", ctypes.c_uint16),
        ("ywrapstep", ctypes.c_uint16), ("line_length", ctypes.c_uint32),
        ("mmio_start", ctypes.c_ulong), ("mmio_len", ctypes.c_uint32),
        ("accel", ctypes.c_uint32), ("capabilities", ctypes.c_uint16),
        ("reserved", ctypes.c_uint16 * 2),
    ]


def channel(value, field):
    if field.length == 0:
        return 0
    maximum = (1 << field.length) - 1
    return ((int(value) * maximum + 127) // 255) << field.offset


class Framebuffer:
    def __init__(self, device):
        self.device = device
        self.fd = os.open(device, os.O_RDWR)
        self.var = VarScreenInfo()
        self.fix = FixScreenInfo()
        import fcntl
        fcntl.ioctl(self.fd, FBIOGET_VSCREENINFO, self.var)
        fcntl.ioctl(self.fd, FBIOGET_FSCREENINFO, self.fix)
        self.width, self.height = self.var.xres, self.var.yres
        self.bpp = self.var.bits_per_pixel
        if self.bpp not in (16, 24, 32):
            raise RuntimeError(f"Unsupported framebuffer depth: {self.bpp} bpp (expected 16/24/32)")
        self.mapping = mmap.mmap(self.fd, self.fix.smem_len, mmap.MAP_SHARED,
                                 mmap.PROT_READ | mmap.PROT_WRITE)
        LOG.info("Framebuffer %s: %sx%s, %s bpp, stride %s",
                 device, self.width, self.height, self.bpp, self.fix.line_length)

    def show(self, image):
        if image.size != (self.width, self.height):
            image = image.resize((self.width, self.height), Image.Resampling.LANCZOS)
        rgb = image.convert("RGB").tobytes()
        bytes_per_pixel = self.bpp // 8
        row_bytes = self.width * bytes_per_pixel
        xoff, yoff = self.var.xoffset, self.var.yoffset
        red, green, blue = self.var.red, self.var.green, self.var.blue
        for y in range(self.height):
            dst = (y + yoff) * self.fix.line_length + xoff * bytes_per_pixel
            src = y * self.width * 3
            if self.bpp == 16 and red.length == 5 and green.length == 6 and blue.length == 5:
                row = bytearray(row_bytes)
                for x in range(self.width):
                    r, g, b = rgb[src+x*3:src+x*3+3]
                    px = channel(r, red) | channel(g, green) | channel(b, blue)
                    struct.pack_into("<H", row, x*2, px)
            else:
                row = bytearray(row_bytes)
                for x in range(self.width):
                    r, g, b = rgb[src+x*3:src+x*3+3]
                    px = channel(r, red) | channel(g, green) | channel(b, blue)
                    if self.var.transp.length:
                        px |= ((1 << self.var.transp.length) - 1) << self.var.transp.offset
                    start = x * bytes_per_pixel
                    row[start:start+bytes_per_pixel] = px.to_bytes(bytes_per_pixel, "little")
            self.mapping[dst:dst+row_bytes] = row

    def close(self):
        self.mapping.close()
        os.close(self.fd)


def demo_data():
    return {
        "fetched_at": datetime.now().astimezone().isoformat(),
        "timezone": "America/Chicago",
        "station_name": "Demo station",
        "observation": {"temperature": {"value": -4.0}, "textDescription": "Partly Cloudy",
                        "relativeHumidity": {"value": 62}, "windSpeed": {"value": 12.0},
                        "windDirection": {"value": 290}},
        "hourly": [
            {"startTime": datetime.now().astimezone().isoformat(), "temperature": 25,
             "shortForecast": "Partly Cloudy", "probabilityOfPrecipitation": {"value": 10},
             "windSpeed": "10 mph"},
            *[{"startTime": f"2026-12-18T{(14+i):02d}:00:00-06:00", "temperature": 24-i*2,
               "shortForecast": ["Mostly Cloudy", "Snow Showers", "Cloudy", "Clear", "Sunny"][i % 5],
               "probabilityOfPrecipitation": {"value": i*10}} for i in range(1, 6)]
        ],
        "daily": [
            {"name": "Today", "isDaytime": True, "startTime": "2026-12-18T06:00:00-06:00",
             "temperature": 28, "shortForecast": "Partly Cloudy"},
            {"name": "Tonight", "isDaytime": False, "temperature": 16, "shortForecast": "Mostly Cloudy"},
            {"name": "Friday", "isDaytime": True, "startTime": "2026-12-19T06:00:00-06:00",
             "temperature": 31, "shortForecast": "Sunny"},
            {"name": "Friday Night", "isDaytime": False, "temperature": 19, "shortForecast": "Clear"},
        ],
        "alerts": [],
    }


def main():
    parser = argparse.ArgumentParser(description="NWS weather dashboard for Waveshare framebuffer")
    parser.add_argument("--demo", action="store_true", help="show sample screens without internet")
    parser.add_argument("--once", action="store_true", help="draw one screen and exit")
    parser.add_argument("--page", type=int, choices=range(4), default=0, help="page to show with --once")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg = load_config()
    fb = Framebuffer(cfg["framebuffer"])
    data = demo_data() if args.demo else load_cached()
    if data is None:
        data = {"hourly": [], "daily": [], "alerts": [], "observation": {},
                "station_name": "Waiting for NWS", "timezone": cfg["timezone"],
                "fetched_at": None}
    last_fetch = 0
    page = args.page if args.once else 0
    try:
        while True:
            now_epoch = time.monotonic()
            if args.demo:
                data = demo_data()
            elif now_epoch - last_fetch >= int(cfg["refresh_seconds"]):
                try:
                    LOG.info("Refreshing NWS weather data")
                    data = fetch_weather(cfg)
                    save_cache(data)
                    last_fetch = now_epoch
                except (requests.RequestException, KeyError, ValueError, RuntimeError) as exc:
                    LOG.exception("Weather refresh failed: %s", exc)
                    last_fetch = now_epoch
                    if not data.get("fetched_at"):
                        data = load_cached() or data
            now = datetime.now().astimezone()
            fb.show(render(data, cfg, page, now))
            if args.once:
                break
            time.sleep(int(cfg["slide_seconds"]))
            page = (page + 1) % 4
    except KeyboardInterrupt:
        LOG.info("Stopping")
    finally:
        fb.close()


if __name__ == "__main__":
    main()
