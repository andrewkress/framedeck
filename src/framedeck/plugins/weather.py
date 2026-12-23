from ..contracts import State
from ..ui import (
    Image,
    ImageDraw,
    ZoneInfo,
    font,
    fit_text,
    rounded,
    temp_text,
    parse_iso,
    local_time,
    condition_icon,
    header,
    footer,
    c_to_f,
    BG,
    PANEL,
    PANEL2,
    WHITE,
    MUTED,
    CYAN,
    YELLOW,
    GREEN,
    RED,
)


def draw_current(img, data, cfg, now):
    d = ImageDraw.Draw(img)
    header(d, cfg, "Current conditions", "01 / 04", now)
    obs = data.get("observation") or {}
    hourly = data.get("hourly") or []
    current_period = hourly[0] if hourly else {}
    desc = obs.get("textDescription") or current_period.get(
        "shortForecast", "Weather unavailable"
    )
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
    d.text(
        (132, 151),
        fit_text(d, desc, font(15, True), 300),
        font=font(15, True),
        fill=CYAN,
    )
    d.text(
        (132, 178),
        (
            f"Feels like {temp_text(feels)}"
            if feels is not None
            else f"Observed at {data.get('station_name','NWS station')}"
        ),
        font=font(11),
        fill=MUTED,
    )
    cards = [
        ("WIND", wind_text, (CYAN)),
        ("DIRECTION", str(wind_dir) + "°" if wind_dir is not None else "--", WHITE),
        ("HUMIDITY", humidity_text, GREEN),
    ]
    for i, (label, value, color) in enumerate(cards):
        x = 18 + i * 151
        rounded(d, (x, 226, x + 140, 286), 10, PANEL2)
        d.text((x + 11, 236), label, font=font(9, True), fill=MUTED)
        d.text((x + 11, 253), value, font=font(19, True), fill=color)
    footer(d, data.get("fetched_at"), now.tzinfo)


def draw_hourly(img, data, cfg, now):
    d = ImageDraw.Draw(img)
    header(d, cfg, "Hourly forecast", "02 / 04", now)
    periods = (data.get("hourly") or [])[:6]
    for i in range(6):
        x = 18 + i * 74
        rounded(d, (x, 76, x + 66, 268), 10, PANEL if i % 2 == 0 else PANEL2)
        if i < len(periods):
            p = periods[i]
            label = (
                "Now"
                if i == 0
                else local_time(
                    p.get("startTime"), data.get("timezone", cfg["timezone"])
                )
            )
            d.text((x + 8, 88), label, font=font(10, True), fill=WHITE)
            condition_icon(d, x + 33, 137, p.get("shortForecast", ""), 0.8)
            d.text(
                (x + 7, 169),
                temp_text(p.get("temperature")),
                font=font(19, True),
                fill=WHITE,
            )
            pop = (p.get("probabilityOfPrecipitation") or {}).get("value")
            d.text(
                (x + 8, 207),
                f"{pop}%" if pop is not None else "--",
                font=font(12, True),
                fill=CYAN,
            )
            desc = fit_text(d, p.get("shortForecast", ""), font(8), 54)
            d.text((x + 6, 238), desc, font=font(8), fill=MUTED)
    d.text(
        (20, 277),
        "Time                 Temp             Precipitation chance",
        font=font(9),
        fill=MUTED,
    )
    footer(d, data.get("fetched_at"), now.tzinfo)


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
        rounded(d, (18, y, 462, y + 44), 9, PANEL if i % 2 == 0 else PANEL2)
        start = parse_iso(p.get("startTime"))
        dayname = (
            start.astimezone(ZoneInfo(data.get("timezone", cfg["timezone"]))).strftime(
                "%a"
            )
            if start
            else p.get("name", "Day")
        )
        d.text((30, y + 13), dayname, font=font(13, True), fill=WHITE)
        condition_icon(d, 112, y + 22, p.get("shortForecast", ""), 0.7)
        desc = fit_text(d, p.get("shortForecast", ""), font(10), 150)
        d.text((134, y + 15), desc, font=font(10), fill=MUTED)
        hi = temp_text(p.get("temperature"))
        lo = temp_text(n.get("temperature")) if n else "--°"
        d.text((355, y + 12), f"{hi} / {lo}", font=font(13, True), fill=WHITE)
    footer(d, data.get("fetched_at"), now.tzinfo)


def draw_alerts(img, data, cfg, now):
    d = ImageDraw.Draw(img)
    alerts = data.get("alerts") or []
    header(d, cfg, "NWS alerts", "04 / 04", now)
    if data.get("unknown"):
        rounded(d, (18, 84, 462, 263), 14, PANEL)
        d.text(
            (240, 168),
            "Alert status unavailable",
            anchor="mm",
            font=font(20, True),
            fill=MUTED,
        )
    elif not alerts:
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
            color = (
                RED
                if sev in ("extreme", "severe")
                else YELLOW if sev == "moderate" else CYAN
            )
            rounded(d, (18, y, 462, y + 59), 10, PANEL)
            d.rounded_rectangle((18, y, 24, y + 59), radius=3, fill=color)
            headline = fit_text(
                d,
                p.get("headline") or p.get("event", "Weather alert"),
                font(12, True),
                410,
            )
            d.text((35, y + 9), headline, font=font(12, True), fill=WHITE)
            detail = (
                f"{p.get('event','Alert')}  •  {p.get('severity','Unknown')} severity"
            )
            d.text(
                (35, y + 32),
                fit_text(d, detail, font(9), 405),
                font=font(9),
                fill=MUTED,
            )
        if len(alerts) > 3:
            d.text(
                (24, 284),
                f"+ {len(alerts)-3} more active alerts",
                font=font(10, True),
                fill=YELLOW,
            )
    footer(d, data.get("fetched_at"), now.tzinfo)


def render(data, cfg, page, now):
    img = Image.new("RGB", (480, 320), BG)
    (draw_current, draw_hourly, draw_daily, draw_alerts)[page](img, data, cfg, now)
    return img




def expiration(feature):
    p = feature["properties"]
    dates = [parse_iso(p.get(k)) for k in ("ends", "expires")]
    return min((dt.timestamp() for dt in dates if dt), default=float("inf"))


def validate(source, data):
    if not isinstance(data, dict):
        raise ValueError(source)
    value = data[source]
    if source == "observation":
        if not isinstance(value["temperature"]["value"], (int, float)):
            raise ValueError(source)
        for field in [
            "windSpeed",
            "windDirection",
            "relativeHumidity",
            "heatIndex",
            "windChill",
        ]:
            if value.get(field) is None:
                value[field] = {}
            if not isinstance(value[field], dict):
                raise ValueError(field)
    else:
        if not isinstance(value, list) or not all(isinstance(p, dict) for p in value):
            raise ValueError(source)
        if source == "alerts":
            for item in value:
                p = item["properties"]
                if not isinstance(p.get("event"), str) or not isinstance(
                    p.get("severity", "Unknown"), str
                ):
                    raise ValueError(source)
                for k in ("ends", "expires"):
                    if p.get(k) and not parse_iso(p[k]):
                        raise ValueError(k)
        else:
            ZoneInfo(data["timezone"])
            if not value or not all(
                isinstance(p.get("temperature"), (float, int))
                and parse_iso(p.get("startTime"))
                for p in value
            ):
                raise ValueError(source)


class Weather:
    def __init__(self, cfg):
        self.cfg = cfg
        self._alert_sample = None

    def alert_color(self, sample, now, stale):
        if not self.cfg.get("alert_icon", True) or sample is None:
            return None
        # Parse dates only when the immutable snapshot changes.
        if sample is not self._alert_sample:
            self._severe_until = self._any_until = float("-inf")
            for alert in sample.payload["alerts"]:
                end = expiration(alert)
                self._any_until = max(self._any_until, end)
                if alert["properties"].get("severity", "").lower() in ("severe", "extreme"):
                    self._severe_until = max(self._severe_until, end)
            self._alert_sample = sample
        if now.timestamp() >= self._any_until:
            return None
        if stale:
            return MUTED
        return RED if now.timestamp() < self._severe_until else YELLOW

    def sources(self, view):
        return ("hourly", "observation") if view == "current" else (view,)

    def state(self, view, data, now, slide):
        if view != "alerts":
            return State()
        active = [a for a in data.get("alerts", []) if expiration(a) > now.timestamp()]
        data["unknown"] = "alerts" not in data or (data.get("stale") and not active)
        data["alerts"] = active
        events = []
        if not data.get("stale"):
            for a in active:
                p = a["properties"]
                if p.get("severity") in slide.get("interrupt", {}).get("severity", []):
                    events.append(
                        (
                            str(a.get("id") or p.get("id") or p["event"]),
                            str(p.get("sent")),
                        )
                    )
        return State(
            slide.get("visible_when", "always") == "always" or bool(active),
            tuple(events),
            min(map(expiration, active), default=float("inf")),
        )

    def render(self, view, data, now):
        if view in ("daily", "hourly") and view not in data:
            img = Image.new("RGB", (480, 320), BG)
            d = ImageDraw.Draw(img)
            header(d, self.cfg, view + " forecast", "", now)
            d.text(
                (240, 160),
                "Forecast unavailable",
                anchor="mm",
                font=font(19, True),
                fill=MUTED,
            )
            return img
        return render(
            data, self.cfg, ["current", "hourly", "daily", "alerts"].index(view), now
        )
