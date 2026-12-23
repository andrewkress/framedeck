import tempfile, time, unittest, threading
from pathlib import Path
from unittest.mock import patch
from datetime import datetime, timezone
import numpy as np
import yaml
from PIL import Image, ImageChops, ImageDraw
from framedeck.ui import CYAN, deck_dots
from framedeck.config import load
from framedeck.contracts import Snapshot, State
from framedeck.display import encode
from framedeck.display.framebuffer import (
    region,
    copy,
    VarScreenInfo,
    FixScreenInfo,
    Bitfield,
)
from framedeck.runtime.scheduler import Rotation
from framedeck.runtime.engine import Engine
from framedeck.runtime.cache import Cache
from framedeck.plugins.system import LinuxMetrics
from framedeck.plugins.nws import Retry, NWS
from framedeck.plugins.weather import Weather, validate
from framedeck.__main__ import export

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "config/framedeck.example.yaml"


class Dashboard(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        self.cfg = load(EXAMPLE)
        self.cfg["cache_dir"] = temp.name

    def engine(self, demo=True):
        engine = Engine(self.cfg, demo)
        self.addCleanup(engine.close)
        return engine

    def test_validation(self):
        for field, value in [
            ("id", "unknown.slide"),
            ("id", "weather.daily"),
            ("refresh_seconds", 0),
            ("duration_seconds", True),
            ("visible_when", "eval"),
        ]:
            cfg = load(EXAMPLE)
            cfg["slides"][0][field] = value
            path = self.path / "bad.yaml"
            path.write_text(yaml.safe_dump(cfg))
            with self.assertRaises(ValueError):
                load(path)

    @patch("requests.Session.get", side_effect=AssertionError)
    def test_export(self, get):
        engine = self.engine()
        export(engine, self.path)
        self.assertEqual(len(list(self.path.glob("*.png"))), 8)
        get.assert_not_called()
        self.assertIn("weather.current", (self.path / "index.html").read_text())
        for path in self.path.glob("*.png"):
            with Image.open(path) as img:
                self.assertEqual(img.size, (480, 320))
                self.assert_dots(img, list(engine.views).index(path.stem), 8)
                if path.stem == "astronomy.sky":
                    self.golden("astronomy", img)

    def assert_dots(self, img, index, count):
        row = [img.getpixel((x, 307)) for x in range(480)]
        for i in range(count):
            center = 228 + 12 * i - 6 * (count - 4)
            self.assertEqual(row[center], CYAN if i == index else (65, 82, 105))
        self.assertEqual(row.count((65, 82, 105)), 6 * (count - 1))

    def test_weather_only_reference(self):
        self.cfg["slides"] = self.cfg["slides"][:4]
        export(self.engine(), self.path)
        for path in self.path.glob("weather.*.png"):
            with Image.open(path) as img:
                self.golden(path.stem.split(".")[1], img)

    def test_reordered_deck(self):
        cfg = yaml.safe_load(EXAMPLE.read_text())
        cfg["plugins"]["weather"]["enabled"] = False
        cfg["slides"][-1]["enabled"] = False
        cfg["slides"].reverse()
        path = self.path / "reordered.yaml"
        path.write_text(yaml.safe_dump(cfg))
        self.cfg = load(path)
        engine = self.engine()
        self.assertEqual(list(engine.views), ["clock.world", "clock.local", "astronomy.sky"])
        export(engine, self.path)
        for i, key in enumerate(engine.views):
            with Image.open(self.path / (key + ".png")) as img:
                self.assert_dots(img, i, 3)

    def golden(self, key, img):
        with Image.open(ROOT / f"tests/golden/{key}.png") as ref:
            self.assertIsNone(ImageChops.difference(ref, img).getbbox(), key)

    def test_alerts(self):
        e = self.engine()
        now = e.wall(e.start)
        p = e.plugins["weather"]
        slide = self.cfg["slides"][3]
        data = {
            "alerts": [
                {"properties": {"event": "Winter Storm Warning", "severity": s}}
                for s in ["Severe", "Moderate", "Minor", "Extreme"]
            ],
            "fetched_at": now.isoformat(),
        }
        self.assertTrue(p.state("alerts", data, now, slide).events)
        image = p.render("alerts", data, now)
        deck_dots(ImageDraw.Draw(image), 3, 4)
        self.golden("warnings", image)
        slide["visible_when"] = "active_alerts"
        data["stale"] = True
        self.assertFalse(p.state("alerts", data, now, slide).events)
        for a in data["alerts"]:
            a["properties"]["expires"] = now.isoformat()
        self.assertFalse(p.state("alerts", data, now, slide).visible)
        self.assertTrue(data["unknown"])

    def test_rotation(self):
        r = Rotation(self.cfg["slides"])
        states = {s["id"]: State() for s in r.slides}
        self.assertEqual(r.select(0, states), "weather.current")
        states["weather.alerts"] = State(events=("new",))
        self.assertEqual(r.select(1, states), "weather.alerts")
        self.assertEqual(r.select(18, states), "weather.alerts")
        self.assertEqual(r.select(19, states), "weather.hourly")
        states["weather.daily"] = State(False)
        states["weather.alerts"] = State(False)
        self.assertEqual(r.select(37, states), "astronomy.sky")
        self.assertEqual(r.select(52, states), "clock.local")
        self.assertIsNone(r.select(40, {}))

    def test_cache(self):
        cache = Cache(self.cfg)
        snap = Snapshot({"alerts": []}, datetime.now(timezone.utc))
        cache.write("alerts", snap)
        self.assertEqual(cache.read("alerts"), snap)
        self.cfg["plugins"]["weather"]["latitude"] = 0
        self.assertIsNone(Cache(self.cfg).read("alerts"))
        (cache.path / "alerts").write_text("{")
        self.assertIsNone(cache.read("alerts"))

    def test_retry(self):
        self.cfg["slides"] = [self.cfg["slides"][3]]
        e = self.engine(False)
        now = e.wall(e.start)
        sample = Snapshot({"alerts": []}, now)
        e.samples["alerts"] = sample
        with patch.object(e.providers["weather"], "fetch", side_effect=Retry(100)):
            e.refresh(0, now)
            with self.assertRaises(Retry):
                e.jobs["alerts"].result()
            e.refresh(1, now)
        self.assertEqual(e.due["alerts"], 101)
        self.assertEqual(e.samples["alerts"], sample)
        self.assertIn("alerts", e.failed)

    def test_background(self):
        e = self.engine()
        e.due["hourly"] = 0
        gate = threading.Event()
        self.addCleanup(gate.set)
        with patch.object(
            e.providers["weather"], "fetch", side_effect=lambda *_: gate.wait(3)
        ):
            end = time.monotonic() + 2
            while time.monotonic() < end and "system.summary" not in e.frames:
                e.tick()
                time.sleep(0.01)
            self.assertIn("system.summary", e.frames)
            self.assertFalse(e.jobs["hourly"].done())
            self.assertIsNotNone(e.tick())
            gate.set()

    def test_render_isolation(self):
        e = self.engine()
        with patch.object(e.plugins["weather"], "render", side_effect=RuntimeError):
            e.tick()
            for job in list(e.jobs.values()):
                try:
                    job.result(timeout=3)
                except RuntimeError:
                    pass
            self.assertIsNotNone(e.tick())
            self.assertEqual(e.rotation.active, "astronomy.sky")
            self.assertNotIn("weather.daily", e.frames)

    def test_offline_restart(self):
        seed = self.engine()
        seed.cache.write("hourly", seed.samples["hourly"])
        self.cfg["slides"] = [self.cfg["slides"][1]]
        e = self.engine(False)
        with patch.object(e.providers["weather"], "fetch", side_effect=Retry()):
            e.refresh(0, e.wall(e.start))
            with self.assertRaises(Retry):
                e.jobs["hourly"].result(timeout=2)
            e.refresh(1, e.wall(e.start))
        self.assertEqual(e.samples["hourly"], seed.samples["hourly"])
        self.assertIn("hourly", e.failed)
        self.assertEqual(e.cache.read("hourly"), seed.samples["hourly"])

    def test_http_retry(self):
        nws = NWS(self.cfg["plugins"]["weather"])
        with patch.object(nws.session, "get") as get:
            response = get.return_value.__enter__.return_value
            response.status_code = 429
            response.headers = {"Retry-After": "27"}
            with self.assertRaises(Retry) as context:
                nws.fetch("alerts", None)
            self.assertEqual(context.exception.delay, 27)
            self.assertEqual(get.call_args.kwargs["timeout"], (3, 10))

    def test_linux(self):
        sampler = LinuxMetrics("/")
        first = sampler.fetch("metrics", None)["metrics"]
        self.assertIsNone(first["cpu"])
        self.assertGreaterEqual(first["uptime"], 0)
        self.assertTrue(0 <= first["memory"] <= 100)

    def test_station_fallback(self):
        nws = NWS(self.cfg["plugins"]["weather"])
        stations = {
            "features": [{"properties": {"stationIdentifier": x}} for x in ["A", "B"]]
        }
        with patch.object(
            nws,
            "get",
            side_effect=[
                {"properties": {"timeZone": "UTC", "observationStations": "url"}},
                stations,
                {"properties": {}},
                {"properties": {"temperature": {"value": 0}}},
            ],
        ):
            data = nws.fetch("observation", None)
            validate("observation", data)
            self.assertEqual(data["station_name"], "B")
        for data in [
            {"alerts": None},
            {"alerts": [{}]},
            {"alerts": [{"properties": {}}]},
        ]:
            with self.assertRaises((KeyError, ValueError)):
                validate("alerts", data)


class Pixels(unittest.TestCase):
    def test_encode(self):
        rgb = np.random.default_rng(7).integers(0, 256, (2, 256, 3), dtype=np.uint8)
        rgb[0] = np.arange(256)[:, None]

        def ref(r, g, b):
            return (
                ((r * 31 + 127) // 255) << 11
                | ((g * 63 + 127) // 255) << 5
                | ((b * 31 + 127) // 255)
            ).to_bytes(2, "little")

        self.assertEqual(
            encode(Image.fromarray(rgb)),
            b"".join(ref(*map(int, p)) for p in rgb.reshape(-1, 3)),
        )

    def test_ili9486_nonstandard_flag(self):
        v = VarScreenInfo(
            xres=480, yres=320, xres_virtual=480, yres_virtual=320,
            bits_per_pixel=16, nonstd=1, rotate=90,
            red=Bitfield(11, 5, 0), green=Bitfield(5, 6, 0), blue=Bitfield(0, 5, 0),
        )
        f = FixScreenInfo(id=b"fb_ili9486", line_length=960, smem_len=307200, visual=2)
        self.assertEqual(region(v, f), (0, 960))
        for obj, key, bad in (
            (f, "id", b"other"), (v, "nonstd", 2), (v.red, "offset", 0),
            (f, "smem_len", 307201), (f, "visual", 3),
        ):
            old = getattr(obj, key)
            setattr(obj, key, bad)
            with self.assertRaises(ValueError):
                region(v, f)
            setattr(obj, key, old)

    def test_region(self):
        v = VarScreenInfo(
            xres=480,
            yres=320,
            bits_per_pixel=16,
            xres_virtual=482,
            yres_virtual=322,
            xoffset=1,
            yoffset=1,
            red=Bitfield(11, 5, 0),
            green=Bitfield(5, 6, 0),
            blue=Bitfield(0, 5, 0),
        )
        f = FixScreenInfo(line_length=964, smem_len=964 * 322, visual=2)
        memory = bytearray(f.smem_len)
        copy(memory, b"a" * 307200, *region(v, f))
        self.assertEqual(
            memory, bytes(964) + (b"\0\0" + b"a" * 960 + b"\0\0") * 320 + bytes(964)
        )
        f.smem_len = 1
        with self.assertRaises(ValueError):
            region(v, f)
        v.bits_per_pixel = 24
        with self.assertRaises(ValueError):
            region(v, f)
