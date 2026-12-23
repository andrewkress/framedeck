import json
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import yaml
from PIL import Image, ImageChops

from framedeck.config import load
from framedeck.http import Retry
from framedeck.plugins.stocks import (
    MissingQuoteKey,
    change,
    merge_quotes,
    quote,
    twelve_rows,
)
from framedeck.runtime.engine import Engine

ROOT = Path(__file__).resolve().parents[1]


class StocksTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.raw = yaml.safe_load((ROOT / "config/framedeck.example.yaml").read_text())
        self.raw["cache_dir"] = tmp.name
        self.opts = self.raw["plugins"]["stocks"]
        self.opts["enabled"] = True
        self.raw["slides"] = [
            s for s in self.raw["slides"] if s["id"] == "stocks.watchlist"
        ]
        self.rows = json.loads((ROOT / "src/framedeck/fixtures/stocks.json").read_text())
        self.symbols = self.opts["symbols"]
        self.api = dict(
            symbol="AAPL",
            exchange="NASDAQ",
            currency="USD",
            close="209.5",
            previous_close="200",
            timestamp=1797863400,
            last_quote_at=1797886740,
            is_market_open=False,
        )

    def engine(self, demo=False):
        path = self.folder / "test.yaml"
        path.write_text(yaml.safe_dump(self.raw))
        e = Engine(load(path), demo)
        self.addCleanup(e.close)
        return e

    def test_toggles(self):
        self.raw["slides"].append(
            dict(id="clock.local", duration_seconds=10, refresh_seconds=60)
        )
        with patch("framedeck.registry.YahooChart") as provider:
            for plugin, slide in [(True, False), (False, True)]:
                self.opts["enabled"] = plugin
                self.raw["slides"][0]["enabled"] = slide
                e = self.engine()
                self.assertEqual(list(e.views), ["clock.local"])
                self.assertNotIn("quotes", e.period)
            provider.assert_not_called()
        self.opts["enabled"] = "false"
        with self.assertRaisesRegex(ValueError, "stocks.enabled"):
            self.engine()

    def test_config(self):
        for values in [[], ["AAPL"], ["A:X", "A:X"], ["A:X"] * 5, ["A:B,C:D"], [False]]:
            self.opts["symbols"] = values
            with self.assertRaisesRegex(ValueError, "stocks.symbols"):
                self.engine()

    @patch("requests.Session.get", side_effect=AssertionError)
    def test_demo(self, get):
        e = self.engine(True)
        snap = e.samples["quotes"]
        rows = snap.payload["quotes"]
        self.opts["provider"] = "file"
        self.opts["file"] = "/unused/in/demo"
        self.opts["symbols"] = ["SHOP:TSX", "SHOP:NASDAQ", "MSFT:NASDAQ", "AAPL:NASDAQ"]
        rows = self.engine(True).samples["quotes"].payload["quotes"]
        self.assertEqual(rows["SHOP:TSX"]["currency"], "CAD")
        self.assertEqual(rows["SHOP:NASDAQ"]["currency"], "USD")
        self.assertTrue(rows["MSFT:NASDAQ"]["delayed"])
        self.assertIsNone(change(rows["SHOP:TSX"]))
        self.assertIsNone(
            change(quote(dict(self.rows["AAPL:NASDAQ"], previous_close=0)))
        )
        self.assertGreater(change(rows["AAPL:NASDAQ"]), 0)
        self.assertLess(change(rows["MSFT:NASDAQ"]), 0)
        _, img = e.render("stocks.watchlist", [snap], False, e.wall(e.start))
        with Image.open(ROOT / "tests/golden/stocks.png") as ref:
            self.assertIsNone(ImageChops.difference(img, ref).getbbox())
        get.assert_not_called()
        self.assertFalse(e.caches["stocks"].path.exists())

    def test_file_partial_and_restart(self):
        path = self.folder / "prices.json"
        self.opts.update(provider="file", file=str(path))
        path.write_text(json.dumps(self.rows))
        e = self.engine()
        now = datetime.fromisoformat("2026-12-23T14:00:00+00:00")
        first = e.fetch("stocks", "quotes", now)
        e.samples["quotes"] = first
        path.write_text(
            json.dumps(
                {
                    "AAPL:NASDAQ": dict(self.rows["AAPL:NASDAQ"], price=223),
                    self.symbols[2]: dict(self.rows[self.symbols[2]], price="nan"),
                    "NVDA:NASDAQ": dict(
                        self.rows["NVDA:NASDAQ"], as_of="2020-03-01T00:00:00Z"
                    ),
                }
            )
        )
        second = e.fetch("stocks", "quotes", now)
        rows = second.payload["quotes"]
        self.assertEqual(rows["AAPL:NASDAQ"]["price"], 223)
        for key in self.symbols[1:]:
            self.assertEqual(rows[key], dict(first.payload["quotes"][key], stale=True))
        path.write_text("{}")
        with self.assertRaises(ValueError):
            e.fetch("stocks", "quotes", now)
        self.assertEqual(self.engine().samples["quotes"], second)
        self.opts["symbols"] = ["AAPL:NASDAQ"]
        self.assertNotIn("quotes", self.engine().samples)

    @patch.dict(os.environ, {"TWELVE_DATA_API_KEY": "test-only"})
    def test_api_and_throttle(self):
        self.symbols = self.symbols[:2]
        self.opts.update(provider="twelve_data", symbols=self.symbols)
        e = self.engine()
        now = datetime.fromisoformat("2026-12-23T14:00:00+00:00")
        client = e.providers["stocks"].client
        with patch.object(
            client, "get", side_effect=[{"AAPL:NASDAQ": self.api}, Retry(120)]
        ) as get:
            e.refresh(0, now)
            first = e.jobs["quotes"].result(timeout=2)
            e.refresh(1, now)
            self.assertEqual(
                get.call_args.kwargs["params"]["symbol"], ",".join(self.symbols)
            )
            self.assertEqual(
                get.call_args.kwargs["headers"], {"Authorization": "apikey test-only"}
            )
            self.assertFalse(get.call_args.kwargs["allow_redirects"])
            self.assertNotIn(
                "test-only", (e.caches["stocks"].path / "quotes").read_text()
            )
            e.refresh(901, now)
            with self.assertRaises(Retry):
                e.jobs["quotes"].result(timeout=2)
            e.refresh(902, now)
            e.refresh(1021, now)
            self.assertEqual(get.call_count, 2)
            self.assertEqual(e.due["quotes"], 1022)
            self.assertIn("quotes", e.failed)
            self.assertEqual(e.samples["quotes"], first)
        with self.assertRaises(Retry):
            twelve_rows({"code": 429, "status": "error"})

    def test_weekend_and_single_quote(self):
        rows = twelve_rows(self.api)
        row = rows["AAPL:NASDAQ"]
        self.assertEqual(
            datetime.fromisoformat(row["as_of"]).timestamp(), self.api["last_quote_at"]
        )
        self.assertEqual(row["session"], "closed")
        row["as_of"] = "2026-12-18T21:00:00Z"
        e = self.engine(True)
        result = merge_quotes(self.symbols, {"quotes": rows}, {})
        self.assertEqual(result["quotes"]["AAPL:NASDAQ"]["session"], "closed")
        from framedeck.contracts import Snapshot

        saturday = datetime.fromisoformat("2026-12-19T12:00:00-06:00")
        with patch("PIL.ImageDraw.ImageDraw.text") as draw:
            e.render("stocks.watchlist", [Snapshot(result, saturday)], False, saturday)
            labels = [c.args[1] for c in draw.call_args_list]
        self.assertIn("Closed", labels)
        self.assertIn("Dec 18, 2026", labels)

    @patch.dict(os.environ, {"TWELVE_DATA_API_KEY": ""})
    def test_missing_key(self):
        self.opts.update(provider="twelve_data", symbols=self.symbols[:2])
        e = self.engine()
        with patch.object(e.providers["stocks"].client, "get") as get:
            with self.assertRaises(MissingQuoteKey):
                e.fetch("stocks", "quotes", e.wall(e.start))
            get.assert_not_called()

    def test_future_quote_does_not_replace_good_row(self):
        old = merge_quotes(self.symbols, {"quotes": self.rows}, {})
        bad = dict(self.rows)
        key = self.symbols[0]
        bad[key] = dict(bad[key], as_of="2099-01-01T00:00:00Z")
        data = merge_quotes(self.symbols, {"quotes": bad, "requested_at": 1797624000}, old)
        self.assertEqual(data["quotes"][key], dict(old["quotes"][key], stale=True))

    def test_card_counts_and_footer(self):
        from framedeck.ui import RED

        for count in range(1, 5):
            with self.subTest(count=count):
                self.opts["symbols"] = self.symbols[:count]
                e = self.engine(True)
                args = "stocks.watchlist", [e.samples["quotes"]], False, e.wall(e.start)
                _, normal = e.render(*args)
                _, alert = e.render(*args, alert=RED)
                self.assertEqual(ImageChops.difference(normal, alert).getbbox(),
                                 (449, 296, 472, 315))
                with patch("PIL.ImageDraw.ImageDraw.text") as draw:
                    e.render("stocks.watchlist", [], False, e.wall(e.start))
                    labels = [c.args[1] for c in draw.call_args_list]
                self.assertEqual(labels.count("Price unavailable"), count)

    def test_chart_identity_and_partial_results(self):
        e = self.engine()
        now = datetime.fromisoformat("2026-12-18T20:00:00+00:00")
        client = e.providers["stocks"].client

        def chart(symbol, kind, exchange):
            meta = dict(
                symbol=symbol, instrumentType=kind, exchangeName=exchange,
                currency="USD", regularMarketTime=int(now.timestamp()),
                regularMarketPrice=105, chartPreviousClose=100,
                currentTradingPeriod={"regular": {"start": 1797620000, "end": 1797627600}},
            )
            return {"chart": {"result": [{"meta": meta}]}}

        responses = [
            chart("AAPL", "EQUITY", "NMS"),
            chart("NVDA", "EQUITY", "NYQ"),
            chart("^DJI", "ETF", "DJI"),
            chart("^GSPC", "INDEX", "SNP"),
        ]
        with patch.object(client, "get", side_effect=responses) as get:
            sample = e.fetch("stocks", "quotes", now)
        self.assertEqual(get.call_count, 4)
        self.assertTrue(get.call_args.args[0].endswith("/%5EGSPC"))
        rows = sample.payload["quotes"]
        self.assertEqual(set(rows), {"AAPL:NASDAQ", "^GSPC"})
        self.assertEqual(change(rows["^GSPC"]), 5)
        self.assertEqual(rows["AAPL:NASDAQ"]["session"], "open")
        with patch("PIL.ImageDraw.ImageDraw.text") as text:
            e.render("stocks.watchlist", [sample], False, now)
            labels = [c.args[1] for c in text.call_args_list]
        for label in ("USD", "PTS", "S&P 500", "Dow"):
            self.assertIn(label, labels)

    def test_chart_throttling(self):
        e = self.engine()
        with patch.object(e.providers["stocks"].client, "get", side_effect=Retry(150)) as get:
            with self.assertRaises(Retry) as failure:
                e.fetch("stocks", "quotes", e.wall(e.start))
        self.assertEqual(failure.exception.delay, 150)
        get.assert_called_once()
