import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from xml.etree.ElementTree import ParseError

import yaml
from PIL import Image, ImageChops

from framedeck.config import load
from framedeck.plugins.news import LIMIT, parse_feed, lines, font, ImageDraw
from framedeck.http import Retry
from framedeck.ui import RED
from framedeck.runtime.engine import Engine

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 18, 20, tzinfo=timezone.utc)
RSS = b"""<rss version="2.0"><channel>
<item><title>Old headline</title><guid>old</guid><pubDate>Fri, 18 Dec 2026 17:00:00 GMT</pubDate></item>
<item><title>&lt;b&gt;Caf&#233;&lt;/b&gt; &amp; snow</title><guid>123</guid>
<link>https://example.org/cafe/?utm_source=x#section</link><pubDate>Fri, 18 Dec 2026 19:00:00 GMT</pubDate></item>
<item><title>Undated</title></item></channel></rss>"""
ATOM = b"""<feed xmlns="http://www.w3.org/2005/Atom">
<entry><title>Duplicate by link</title><id>different</id><link href="https://example.org/cafe"/>
<updated>2026-12-18T18:30:00Z</updated></entry>
<entry><title>Duplicate by ID</title><id>123</id><updated>2026-12-18T18:20:00Z</updated></entry>
<entry><title>New release</title><id>new</id><published>2026-12-18T19:50:00Z</published></entry></feed>"""


class NewsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "news.yaml"
        self.raw = yaml.safe_load((ROOT / "config/framedeck.example.yaml").read_text())
        self.raw["cache_dir"] = tmp.name
        self.opts = self.raw["plugins"]["news"]
        self.opts["enabled"] = True
        self.opts.pop("layout")  # Existing configurations default to combined.
        self.opts["feeds"][1] = dict(label="Science", url="https://example.org/science")
        self.raw["slides"] = [
            s for s in self.raw["slides"] if s["id"] == "news.headlines"
        ]

    def engine(self, demo=False):
        self.path.write_text(yaml.safe_dump(self.raw))
        engine = Engine(load(self.path), demo)
        self.addCleanup(engine.close)
        return engine

    def test_switches(self):
        self.opts["feeds"][1]["enabled"] = False
        self.assertEqual(len(self.engine().period), 1)
        self.raw["slides"].append(
            dict(id="clock.local", duration_seconds=5, refresh_seconds=60)
        )
        with patch("framedeck.registry.FeedProvider") as provider:
            for plugin, slide in [(True, False), (False, True)]:
                self.opts["enabled"] = plugin
                self.raw["slides"][0]["enabled"] = slide
                self.assertFalse(self.engine().period)
            provider.assert_not_called()

    def test_config(self):
        for url in [
            "file:///bad",
            "https://user:pass@example.org/",
            "http://example.org",
            self.opts["feeds"][0]["url"],
        ]:
            self.opts["feeds"][1]["url"] = url
            with self.assertRaises(ValueError):
                self.engine()
        self.opts["feeds"].pop()
        self.opts["max_age_hours"] = 0
        with self.assertRaises(ValueError):
            self.engine()

    @patch("requests.Session.get", side_effect=AssertionError)
    def test_demo(self, get):
        self.raw["slides"] = yaml.safe_load(
            (ROOT / "config/framedeck.example.yaml").read_text()
        )["slides"]
        e = self.engine(True)
        key = "news.headlines"
        self.assertEqual(e.positions[key], 5)
        samples = [e.samples[source] for source in e.views[key][3]]
        _, img = e.render(key, samples, False, e.wall(e.start))
        _, alert = e.render(key, samples, False, e.wall(e.start), RED)
        self.assertEqual(ImageChops.difference(img, alert).getbbox(), (449, 296, 472, 315))
        with Image.open(ROOT / "tests/golden/news.png") as golden:
            self.assertIsNone(ImageChops.difference(img, golden).getbbox())
        self.assertFalse(e.caches["news"].path.exists())
        get.assert_not_called()

    def test_per_feed_export(self):
        from framedeck.__main__ import export

        self.raw = yaml.safe_load((ROOT / "config/framedeck.example.yaml").read_text())
        self.raw["plugins"]["news"]["enabled"] = True
        e = self.engine(True)
        out = self.path.parent / "preview"
        export(e, out)
        self.assertEqual(len(e.views), 10)
        self.assertEqual(list(e.views)[5:7], ["news.headlines", "news.headlines-2"])
        for key, name in zip(list(e.views)[5:7], ["nasa", "world"]):
            self.assertIn(key, (out / "index.html").read_text())
            with Image.open(out / f"{key}.png") as img, Image.open(
                ROOT / f"tests/golden/news-{name}.png"
            ) as ref:
                self.assertIsNone(ImageChops.difference(img, ref).getbbox())

    def test_separate_feeds(self):
        self.opts["layout"] = "per_feed"
        e = self.engine()
        a, b = e.period
        self.assertEqual([v[3] for v in e.views.values()], [(a,), (b,)])
        self.assertEqual([p["duration_seconds"] for p in e.rotation.slides], [15, 15])
        data = {a: parse_feed(RSS, NOW), b: parse_feed(ATOM, NOW), "stale_sources": {a}}
        for slide, label, stale in zip(e.rotation.slides, ["NASA", "Science"], [True, False]):
            e.plugins["news"].state("headlines", data, NOW, slide)
            self.assertEqual(data["feed_label"], label)
            self.assertEqual({x["label"] for x in data["headlines"]}, {label})
            self.assertEqual({x["stale"] for x in data["headlines"]}, {stale})
        self.opts["feeds"][0]["enabled"] = False
        single = self.engine()
        self.assertEqual(list(single.period), [b])
        self.assertEqual(list(single.views), ["news.headlines"])
        self.opts["layout"] = "typo"
        with self.assertRaises(ValueError):
            self.engine()

    def test_merge_sort_and_deduplicate(self):
        e = self.engine()
        a, b = e.period
        data = {a: parse_feed(RSS, NOW), b: parse_feed(ATOM, NOW)}
        e.plugins["news"].state("headlines", data, NOW, {})
        self.assertEqual(
            [r["title"] for r in data["headlines"]],
            ["New release", "Café & snow", "Old headline"],
        )
        self.assertEqual(data["headlines"][0]["age"], 600)
        self.assertEqual(data["headlines"][0]["label"], "Science")

    def test_reject_xml(self):
        for raw in [
            b"x" * (LIMIT + 1),
            b"<rss>",
            b"<html/>",
            b"<rss><channel><item/></channel></rss>",
            b'<!DOCTYPE rss [<!ENTITY e SYSTEM "file:///missing">]><rss><channel/></rss>',
            b'<!DOCTYPE rss [<!ENTITY e "x">]><rss><channel/></rss>',
            b"<rss>" + b"<x>" * 60 + b"</x>" * 60 + b"</rss>",
        ]:
            with self.assertRaises((ValueError, ParseError)):
                parse_feed(raw, NOW)

    def test_long_title(self):
        title = parse_feed(
            b"<rss><channel><item><title>"
            + b"Word " * 10000
            + b"</title></item></channel></rss>",
            NOW,
        )[0]["title"]
        self.assertLessEqual(len(title), 320)
        draw = ImageDraw.Draw(Image.new("RGB", (480, 320)))
        wrapped = lines(draw, title, font(15, True))
        self.assertTrue(wrapped[-1].endswith("…"))
        self.assertTrue(
            all(draw.textlength(text, font=font(15, True)) <= 416 for text in wrapped)
        )

    def test_undated_expiry(self):
        e = self.engine()
        source = next(iter(e.period))
        plugin = e.plugins["news"]
        later = NOW + timedelta(hours=73)
        data = plugin.merge(
            {source: parse_feed(RSS, later)}, {source: parse_feed(RSS, NOW)}
        )
        plugin.state("headlines", data, later, {})
        self.assertEqual(data["headlines"], [])

    def test_independent_recovery(self):
        e = self.engine()
        a, b = e.period
        clients = e.providers["news"].clients
        with patch.object(
            clients[a], "read", side_effect=[RSS, Retry(120)]
        ) as request, patch.object(clients[b], "read", return_value=ATOM):
            for start in (0, 901):
                e.refresh(start, NOW)
                for job in list(e.jobs.values()):
                    job.exception(timeout=3)
                e.refresh(start + 1, NOW)
            self.assertEqual(request.call_count, 2)
            self.assertEqual(e.due[a], 1022)
            self.assertEqual(e.failed, {a})
            self.assertEqual(self.engine().samples, e.samples)
        data = {
            "stale_sources": {a},
            a: e.samples[a].payload[a],
            b: [e.samples[b].payload[b][0]],
        }
        e.plugins["news"].state("headlines", data, NOW, {})
        self.assertEqual(data["headlines"][0]["label"], "Science")
        self.assertFalse(data["headlines"][0]["stale"])
        self.assertTrue(data["headlines"][1]["stale"])
        self.assertEqual(data["headlines"][1]["age"], 3600)
        self.assertEqual(data["headlines"][1]["label"], "NASA")
        self.opts["feeds"][0]["url"] = "https://example.org/new"
        self.assertEqual(set(self.engine().samples), {b})

    def test_no_article_fetch(self):
        e = self.engine()
        source = next(iter(e.period))
        with patch.object(e.providers["news"].clients[source].session, "get") as get:
            response = get.return_value.__enter__.return_value
            response.status_code = 200
            response.iter_content.return_value = [RSS]
            e.fetch("news", source, NOW)
            get.assert_called_once()
            self.assertFalse(get.call_args.kwargs["allow_redirects"])
            response.iter_content.return_value = [b"x" * (LIMIT + 1)]
            with self.assertRaises(ValueError):
                e.fetch("news", source, NOW)
