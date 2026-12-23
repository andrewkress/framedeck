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
    header,
)


class Clock:
    def __init__(self, cfg):
        self.cfg = cfg

    def state(self, *args):
        return State()

    def sources(self, view):
        return ()

    def render(self, view, data, now):
        img = Image.new("RGB", (480, 320), BG)
        d = ImageDraw.Draw(img)
        if view == "local":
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
