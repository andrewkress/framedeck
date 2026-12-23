from datetime import datetime, timezone
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml
from PIL import Image, ImageChops

from framedeck.ui.quotes import card_boxes
from framedeck.config import load
from framedeck.http import Retry
from framedeck.plugins.crypto import price_label
from framedeck.runtime.engine import Engine

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "crypto_prices"
NOW = datetime.fromtimestamp(1797624000, timezone.utc)


class CryptoTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "config.yaml"
        self.raw = yaml.safe_load((ROOT / "config/framedeck.example.yaml").read_text())
        self.raw["cache_dir"] = directory.name
        self.opts = self.raw["plugins"]["crypto"]
        self.opts["enabled"] = True
        self.raw["slides"] = [
            s for s in self.raw["slides"] if s["id"] == "crypto.watchlist"
        ]
        self.fixture = json.loads((ROOT / "src/framedeck/fixtures/crypto.json").read_text())

    def engine(self, demo=False):
        self.path.write_text(yaml.safe_dump(self.raw, sort_keys=False))
        e = Engine(load(self.path), demo)
        self.addCleanup(e.close)
        return e

    def test_switches(self):
        self.raw["slides"].append(
            dict(id="clock.local", duration_seconds=5, refresh_seconds=60)
        )
        with patch("framedeck.registry.CoinGecko") as provider:
            for plugin, slide in [(False, True), (True, False)]:
                self.opts["enabled"] = plugin
                self.raw["slides"][0]["enabled"] = slide
                e = self.engine()
                self.assertEqual(list(e.views), ["clock.local"])
                self.assertNotIn(SOURCE, e.period)
            provider.assert_not_called()
        self.opts["enabled"] = "false"
        with self.assertRaisesRegex(ValueError, "crypto.enabled"):
            self.engine()

    def test_validation(self):
        for assets in [
            {},
            {"btc,eth": "BTC"},
            {"bitcoin": 1},
            {str(i): "COIN" for i in range(5)},
        ]:
            self.opts["assets"] = assets
            with self.assertRaises(ValueError):
                self.engine()
        self.opts["assets"] = {"bitcoin": "BTC"}
        self.opts["currency"] = "usd,eur"
        with self.assertRaisesRegex(ValueError, "crypto.currency"):
            self.engine()

    @patch("requests.Session.get", side_effect=AssertionError)
    def test_fixture(self, get):
        e = self.engine(True)
        sample = e.samples[SOURCE]
        rows = sample.payload[SOURCE]
        self.assertEqual(rows["solana"]["change"], 0)
        self.assertIsNone(rows["dogecoin"]["change"])
        self.assertEqual(price_label(rows["dogecoin"]["price"]), "0.14638")
        self.assertNotEqual(price_label(0.00000023), "0.00")
        _, image = e.render("crypto.watchlist", [sample], False, e.wall(e.start))
        with Image.open(ROOT / "tests/golden/crypto.png") as ref:
            self.assertIsNone(ImageChops.difference(image, ref).getbbox())
        self.assertFalse(e.caches["crypto"].path.exists())
        get.assert_not_called()

    def test_ticker_collision(self):
        self.opts["assets"] = {"bitcoin": "BTC", "wrapped-bitcoin": "BTC"}
        e = self.engine(True)
        rows = e.samples[SOURCE].payload[SOURCE]
        self.assertNotEqual(rows["bitcoin"]["price"], rows["wrapped-bitcoin"]["price"])

    @patch.dict(os.environ, {"COINGECKO_DEMO_API_KEY": "fixture-key"})
    def test_batch_and_currency_isolation(self):
        e = self.engine()
        with patch.object(
            e.providers["crypto"].client, "get", return_value=self.fixture
        ) as get:
            snap = e.fetch("crypto", SOURCE, NOW)
        get.assert_called_once()
        args = get.call_args.kwargs
        self.assertEqual(args["params"]["ids"], "bitcoin,ethereum,solana,dogecoin")
        self.assertEqual(args["headers"], {"x-cg-demo-api-key": "fixture-key"})
        self.assertNotIn("fixture-key", (e.caches["crypto"].path / SOURCE).read_text())
        self.assertEqual(self.engine().samples[SOURCE], snap)
        self.opts["currency"] = "EUR"
        self.assertNotIn(SOURCE, self.engine().samples)
        euro = self.engine(True).samples[SOURCE].payload
        self.assertEqual(euro["currency"], "eur")
        self.assertNotEqual(
            snap.payload[SOURCE]["bitcoin"]["price"], euro[SOURCE]["bitcoin"]["price"]
        )
        with self.assertRaises(ValueError):
            self.engine().caches["crypto"].validate(SOURCE, snap.payload)

    @patch.dict(os.environ, {"COINGECKO_DEMO_API_KEY": ""})
    def test_partial_and_regressed(self):
        e = self.engine()
        now = NOW
        partial = {
            "bitcoin": dict(
                self.fixture["bitcoin"], usd=50000, last_updated_at=1797623999
            ),
            "solana": dict(self.fixture["solana"], usd=float("nan")),
            "ethereum": dict(self.fixture["ethereum"], last_updated_at=1),
        }
        with patch.object(
            e.providers["crypto"].client, "get", side_effect=[self.fixture, partial, {}]
        ) as get:
            first = e.fetch("crypto", SOURCE, now)
            self.assertEqual(get.call_args.kwargs["headers"], {})
            e.samples[SOURCE] = first
            second = e.fetch("crypto", SOURCE, now)
            rows = second.payload[SOURCE]
            self.assertEqual(rows["bitcoin"]["price"], 50000)
            for asset in ("ethereum", "solana", "dogecoin"):
                self.assertEqual(
                    rows[asset], dict(first.payload[SOURCE][asset], stale=True)
                )
            e.samples[SOURCE] = second
            with self.assertRaises(ValueError):
                e.fetch("crypto", SOURCE, now)
        self.assertEqual(self.engine().samples[SOURCE], second)

    def test_throttling(self):
        e = self.engine()
        now = NOW
        with patch.object(e.providers["crypto"].client.session, "get") as get:
            response = get.return_value.__enter__.return_value
            response.status_code = 429
            response.headers = {"Retry-After": "150"}
            e.refresh(0, now)
            with self.assertRaises(Retry):
                e.jobs[SOURCE].result(timeout=3)
            e.refresh(1, now)
            e.refresh(150, now)
            self.assertIn(SOURCE, e.failed)
            self.assertEqual(e.due[SOURCE], 151)
            get.assert_called_once()

    def test_future_quote_cannot_pin_cache(self):
        e = self.engine()
        now = NOW
        self.fixture["bitcoin"]["last_updated_at"] = int(now.timestamp()) + 86400
        with patch.object(e.providers["crypto"].client, "get", return_value=self.fixture):
            sample = e.fetch("crypto", SOURCE, now)
        self.assertNotIn("bitcoin", sample.payload[SOURCE])
        self.assertIn("ethereum", sample.payload[SOURCE])

    def test_shared_footer_and_stale_quotes(self):
        from framedeck.ui import RED, CYAN

        e = self.engine(True)
        key = "crypto.watchlist"
        args = key, [e.samples[SOURCE]], False, e.wall(e.start)
        _, normal = e.render(*args)
        _, alert = e.render(*args, alert=RED)
        self.assertEqual(ImageChops.difference(normal, alert).getbbox(), (449, 296, 472, 315))
        self.assertEqual(alert.getpixel((245, 306)), CYAN)
        _, stale = e.render(key, args[1], True, args[3])
        diff = ImageChops.difference(normal, stale)
        for box in card_boxes(4):
            self.assertIsNotNone(diff.crop(box).getbbox())

    def test_adaptive_layout_and_missing_quotes(self):
        assets = list(self.opts["assets"].items())
        for count in range(1, 5):
            with self.subTest(count=count):
                self.opts["assets"] = dict(assets[:count])
                e = self.engine(True)
                key = "crypto.watchlist"
                now = e.wall(e.start)
                _, full = e.render(key, [e.samples[SOURCE]], False, now)
                _, empty = e.render(key, [], False, now)
                boxes = list(card_boxes(count))
                self.assertEqual(len(boxes), count)
                self.assertEqual(boxes[0][2], 462 if count in (1, 3) else 236)
                self.assertEqual(boxes[0][3], 291 if count <= 2 else 167)
                for left, top, right, bottom in boxes:
                    title = left, top, right, top + 35
                    self.assertIsNone(ImageChops.difference(
                        full.crop(title), empty.crop(title)
                    ).getbbox())
                    self.assertIsNotNone(ImageChops.difference(
                        full.crop((left, top, right, bottom)),
                        empty.crop((left, top, right, bottom))
                    ).getbbox())
