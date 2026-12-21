import shutil
from pathlib import Path
from zoneinfo import ZoneInfo
from ..contracts import State
from ..ui import (
    Image,
    ImageDraw,
    font,
    rounded,
    fit_text,
    BG,
    PANEL,
    PANEL2,
    WHITE,
    CYAN,
    MUTED,
    GREEN,
    YELLOW,
    header,
)


class Linux:
    def __init__(self, path):
        self.path = path
        self.previous = None

    def fetch(self, source, now):
        cpu = list(
            map(int, Path("/proc/stat").read_text().splitlines()[0].split()[1:9])
        )
        total, idle = sum(cpu), sum(cpu[3:5])
        load = None
        if self.previous:
            t, i = self.previous
            if total > t and idle >= i:
                load = max(0, 100 * (1 - (idle - i) / (total - t)))
        self.previous = total, idle
        mem = {
            row.split(":")[0]: int(row.split()[1])
            for row in Path("/proc/meminfo").read_text().splitlines()
        }
        disk = shutil.disk_usage(self.path)
        try:
            temp = (
                float(Path("/sys/class/thermal/thermal_zone0/temp").read_text()) / 1000
            )
        except (OSError, ValueError):
            temp = None
        return {
            "metrics": dict(
                cpu=load,
                memory=100 * (1 - mem["MemAvailable"] / mem["MemTotal"]),
                disk=100 * disk.used / disk.total,
                temp=temp,
                uptime=int(float(Path("/proc/uptime").read_text().split()[0])),
            )
        }


class Local:
    def __init__(self, cfg):
        self.cfg = cfg

    def state(self, *args):
        return State()

    def sources(self, view):
        return ("metrics",) if view == "summary" else ()

    def render(self, view, data, now):
        img = Image.new("RGB", (480, 320), BG)
        d = ImageDraw.Draw(img)
        if view == "summary":
            header(d, {"location_name": "System monitor"}, "Resource usage", "", now)
            m = data.get("metrics", {})
            for i, (k, label, color) in enumerate(
                [
                    ("cpu", "CPU", CYAN),
                    ("memory", "MEMORY", GREEN),
                    ("disk", "DISK", CYAN),
                    ("temp", "TEMPERATURE", YELLOW),
                ]
            ):
                x, y = 18 + 226 * (i % 2), 72 + 100 * (i // 2)
                rounded(d, (x, y, x + 218, y + 91))
                d.text((x + 14, y + 10), label, font=font(11, True), fill=MUTED)
                value = m.get(k)
                unit = "°C" if k == "temp" else "%"
                d.text(
                    (x + 14, y + 26),
                    "--" if value is None else f"{value:.0f}{unit}",
                    font=font(30, True),
                    fill=WHITE,
                )
                if k != "temp":
                    rounded(d, (x + 14, y + 72, x + 204, y + 77), 3, PANEL2)
                    if value:
                        rounded(
                            d,
                            (x + 14, y + 72, x + 14 + round(1.9 * value), y + 77),
                            3,
                            color,
                        )
            u = m.get("uptime")
            label = (
                "Sampling…"
                if u is None
                else f"Uptime   {u//86400}d  {u//3600%24}h  {u//60%60}m"
            )
            d.text((18, 282), label, font=font(14, True), fill=CYAN)
        elif view == "local":
            rounded(d, (18, 22, 462, 298), 18)
            for y, label, size, color in [
                (67, str(now.tzinfo).replace("_", " "), 18, CYAN),
                (148, now.strftime("%-I:%M %p"), 73, WHITE),
                (233, now.strftime("%A, %B %-d"), 21, MUTED),
            ]:
                size_font = font(size, True)
                d.text(
                    (240, y),
                    fit_text(d, label, size_font, 420),
                    font=size_font,
                    fill=color,
                    anchor="mm",
                )
        else:
            header(d, {"location_name": "World clocks"}, "Local time by city", "", now)
            for i, zone in enumerate(self.cfg["world_zones"]):
                local = now.astimezone(ZoneInfo(zone))
                y = 72 + i * 58
                rounded(d, (18, y, 462, y + 50), 10, PANEL if i % 2 == 0 else PANEL2)
                d.text(
                    (33, y + 25),
                    fit_text(
                        d, zone.split("/")[-1].replace("_", " "), font(18, True), 193
                    ),
                    font=font(18, True),
                    fill=WHITE,
                    anchor="lm",
                )
                d.text(
                    (235, y + 25),
                    local.strftime("%a %-d"),
                    font=font(13),
                    fill=MUTED,
                    anchor="lm",
                )
                d.text(
                    (447, y + 25),
                    local.strftime("%-I:%M %p"),
                    font=font(21, True),
                    fill=CYAN,
                    anchor="rm",
                )
        return img
