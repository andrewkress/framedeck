"""Opt-in, accelerated full demo rotation through the real scheduler and writer."""

import time, threading, statistics
from pathlib import Path
from tempfile import TemporaryDirectory
import yaml
from framedeck.config import load
from framedeck.runtime.engine import Engine
from framedeck.__main__ import run
from framedeck.display import encode
from timeit import repeat
from PIL import Image

# Opt in only for this demo. The live sampling pass below enables Linux alone.
raw = yaml.safe_load(Path("config/framedeck.example.yaml").read_text())
for name in ("news", "crypto", "stocks"):
    raw["plugins"][name]["enabled"] = True
for league in ("mlb", "nfl", "standings"):
    raw["plugins"]["sports"][league]["enabled"] = True
with TemporaryDirectory() as directory:
    path = Path(directory) / "demo.yaml"
    path.write_text(yaml.safe_dump(raw, sort_keys=False))
    cfg = load(path)
assert [s["id"] for s in cfg["slides"][3:13]] == [
    "weather.alerts",
    "astronomy.sky",
    "news.headlines",
    "sports.mlb",
    "sports.nfl",
    "sports.live",
    "sports.standings",
    "crypto.watchlist",
    "stocks.watchlist",
    "clock.local",
]
for s in cfg["slides"]:
    s["duration_seconds"] = 1
stop = threading.Event()
engine = Engine(cfg, True, encode)
assert list(engine.views)[4:15] == [
    "astronomy.sky",
    "news.headlines",
    "news.headlines-2",
    "sports.mlb",
    "sports.nfl",
    "sports.live",
    "sports.standings.nfc-north",
    "sports.standings.nfc",
    "crypto.watchlist",
    "stocks.watchlist",
    "clock.local",
]


class Sink:
    def __init__(self):
        self.order = []

    def show(self, frame):
        assert len(frame) == 307200
        for key, (_, data) in list(engine.frames.items()):
            if frame == data:
                self.order.append(key)
                print(key, flush=True)
                break
        if len(self.order) == len(engine.views) + 1:
            stop.set()


sink = Sink()
timer = threading.Timer(35, stop.set)
timer.start()
try:
    run(engine, sink, False, stop)
finally:
    engine.close()
    timer.cancel()
assert sink.order == list(engine.views) + ["weather.current"], sink.order
img = Image.open("tests/golden/current.png")
print(
    "median encode ms",
    statistics.median(repeat(lambda: encode(img), number=10, repeat=5)) * 100,
)
cfg["slides"] = [s for s in cfg["slides"] if s["id"] == "system.summary"]
cfg["slides"][0]["refresh_seconds"] = 1
e = Engine(cfg, False)
try:
    for i in range(40):
        f = e.tick()
        time.sleep(0.05)
    print("live metrics fields:", list(e.samples["metrics"].payload["metrics"]))
    assert e.samples["metrics"].payload["metrics"]["cpu"] is not None and f is not None
finally:
    e.close()
