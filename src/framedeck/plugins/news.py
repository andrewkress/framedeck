"""Bounded RSS and Atom ingestion. Article links are identifiers only."""

import hashlib
import json
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from xml.etree import ElementTree as ET

from ..contracts import State
from ..http import HttpClient, Retry
from ..ui import (
    BG,
    CYAN,
    MUTED,
    PANEL,
    PANEL2,
    WHITE,
    YELLOW,
    Image,
    ImageDraw,
    font,
    header,
    rounded,
    fit_text,
)

LIMIT = 1024 * 1024
MAX_ITEMS = 40


class FeedTree(ET.TreeBuilder):
    """Reject DTDs before entity declarations and bound the in-memory tree."""

    def __init__(self):
        super().__init__()
        self.count = self.depth = 0

    def doctype(self, name, pubid, system):
        raise ValueError("feed DTD prohibited")

    def start(self, tag, attrs):
        self.depth += 1
        self.count += 1
        if self.depth > 48 or self.count > 12000:
            raise ValueError("feed complexity limit")
        return super().start(tag, attrs)

    def end(self, tag):
        self.depth -= 1
        return super().end(tag)


class PlainTitle(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def plain_title(text):
    parser = PlainTitle()
    try:
        parser.feed(text[:2048])
        parser.close()
    except (AssertionError, ValueError):
        return ""
    return " ".join(" ".join(parser.parts).split())[:320]


def publication(raw):
    if not raw:
        return None
    try:
        try:
            dt = parsedate_to_datetime(raw)
        except (TypeError, ValueError):
            dt = datetime.fromisoformat(raw)
        return int((dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).timestamp())
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def identity(text):
    return hashlib.sha256(text.encode()).hexdigest()


def canonical(url):
    try:
        p = urlsplit(url)
        if p.scheme not in ("http", "https") or not p.hostname:
            return ""
        query = "&".join(
            x
            for x in p.query.split("&")
            if not x.lower().startswith(("utm_", "fbclid=", "gclid="))
        )
        return urlunsplit((p.scheme, p.netloc.lower(), p.path.rstrip("/"), query, ""))
    except ValueError:
        return ""


def parse_feed(raw, now):
    if len(raw) > LIMIT:
        raise ValueError("feed too large")
    root = ET.fromstring(raw, parser=ET.XMLParser(target=FeedTree()))
    name = root.tag.split("}")[-1]
    if name == "rss":
        channel = root.find("{*}channel")
        if channel is None:
            raise ValueError("missing RSS channel")
        entries = channel.findall("{*}item")
    elif name == "feed":
        entries = root.findall("{*}entry")
    else:
        raise ValueError("expected RSS or Atom")
    items = []
    for entry in entries[:200]:
        node = entry.find("{*}title")
        if node is None:
            continue
        title = plain_title(" ".join(node.itertext()))
        if not title:
            continue
        guid = (entry.findtext("{*}guid") or entry.findtext("{*}id") or "").strip()
        link = next(
            (
                n.get("href") or n.text or ""
                for n in entry.findall("{*}link")
                if n.get("rel", "alternate") == "alternate"
            ),
            "",
        )
        link = canonical(link.strip())
        keys = [identity(x) for x in (guid, link) if x] or [identity(title.casefold())]
        date = next(
            (
                entry.findtext("{*}" + tag)
                for tag in ("pubDate", "published", "updated", "date")
                if entry.findtext("{*}" + tag)
            ),
            None,
        )
        items.append(
            dict(
                title=title,
                keys=keys,
                published=publication(date),
                seen=int(now.timestamp()),
            )
        )
    if entries and not items:
        raise ValueError("no readable feed items")
    return sorted(items, key=lambda x: x["published"] or 0, reverse=True)[:MAX_ITEMS]


class FeedProvider:
    def __init__(self, feeds, demo, per_feed=False):
        self.per_feed = per_feed
        self.feeds = feeds
        self.clients = {}
        if demo:
            self.fixture = json.loads(
                Path(__file__).resolve().parents[1].joinpath("news.json").read_text()
            )
        else:
            for source, feed in feeds.items():
                self.clients[source] = HttpClient(
                    "https://" + urlsplit(feed["url"]).netloc
                )

    def fetch(self, source, now):
        if not self.clients:
            group = list(self.feeds).index(source) if self.per_feed else 0
            group %= len(self.fixture) // 3
            items = [
                dict(
                    title=x["title"],
                    keys=[identity(x["title"])],
                    published=int(now.timestamp()) - 60 * x["minutes"],
                    seen=int(now.timestamp()),
                    demo_label=x["label"],
                )
                for x in self.fixture[group * 3 : group * 3 + 3]
            ]
            return {source: items}
        client = self.clients[source]
        client.deadline = time.monotonic() + 25
        try:
            raw = client.read(
                self.feeds[source]["url"],
                LIMIT,
                headers={"User-Agent": "FrameDeck/0.1 RSS reader"},
                allow_redirects=False,
            )
        except Retry as exc:
            raise Retry(max(60, exc.delay)) from exc
        return {source: parse_feed(raw, now)}


def age_label(seconds):
    if seconds < 60:
        return "Just now"
    if seconds < 3600:
        return f"{seconds//60} min ago"
    if seconds < 86400:
        return f"{seconds//3600} hr ago"
    days = seconds // 86400
    return f"{days} day{'s' if days!=1 else ''} ago"


def lines(draw, title, face):
    words = title.split()
    first = words.pop(0)
    while words and draw.textlength(first + " " + words[0], font=face) <= 416:
        first += " " + words.pop(0)
    return fit_text(draw, first[:72], face, 416), fit_text(
        draw, " ".join(words)[:72], face, 416
    )


class News:
    def __init__(self, options):
        self.feeds = {
            "rss_" + identity(f["url"])[:24]: f
            for f in options["feeds"]
            if f.get("enabled", True)
        }
        self.per_feed = options.get("layout") == "per_feed"
        self.max_age = 3600 * options.get("max_age_hours", 72)

    def sources(self, view):
        return tuple(self.feeds)

    def pages(self, slide):
        if not self.per_feed:
            yield slide, self.sources("headlines")
            return
        for index, source in enumerate(self.feeds, 1):
            key = slide["id"] if index == 1 else f'{slide["id"]}-{index}'
            yield dict(slide, id=key, source=source), (source,)

    def validate(self, source, data):
        rows = data[source]
        if not isinstance(rows, list) or len(rows) > MAX_ITEMS:
            raise ValueError("invalid feed cache")
        for item in rows:
            if not (
                isinstance(item["title"], str)
                and item["title"].strip()
                and len(item["title"]) <= 320
                and type(item["seen"]) is int
                and (item["published"] is None or type(item["published"]) is int)
                and isinstance(item["keys"], list)
                and 1 <= len(item["keys"]) <= 2
                and all(isinstance(k, str) for k in item["keys"])
            ):
                raise ValueError("invalid headline")

    def merge(self, payload, previous):
        # Undated stories expire relative to their first appearance, even after a restart.
        source = next(iter(payload))
        old = {
            k: item["seen"] for item in previous.get(source, []) for k in item["keys"]
        }
        for item in payload[source]:
            item["seen"] = min(old.get(k, item["seen"]) for k in item["keys"])
        return payload

    def state(self, view, data, now, slide):
        candidates = []
        sources = (slide["source"],) if "source" in slide else self.feeds
        if "source" in slide:
            data["feed_label"] = self.feeds[slide["source"]]["label"]
        for source in sources:
            feed = self.feeds[source]
            for item in data.get(source, []):
                timestamp = (
                    item["published"] if item["published"] is not None else item["seen"]
                )
                age = int(now.timestamp()) - timestamp
                if 0 <= age < self.max_age:
                    candidates.append(
                        dict(
                            item,
                            label=item.get("demo_label", feed["label"]),
                            age=age,
                            stale=source in data.get("stale_sources", ()),
                        )
                    )
        # Reserve space for healthy feeds before using cached fallback stories.
        candidates.sort(key=lambda x: (x["stale"], x["published"] is None, x["age"]))
        selected = []
        seen = set()
        for item in candidates:
            if not seen.intersection(item["keys"]):
                selected.append(item)
                seen.update(item["keys"])
                if len(selected) == 3:
                    break
        data["headlines"] = sorted(
            selected, key=lambda x: (x["published"] is None, x["age"])
        )
        return State()

    def render(self, view, data, now):
        image = Image.new("RGB", (480, 320), BG)
        d = ImageDraw.Draw(image)
        title = "News"
        if "feed_label" in data:
            title = fit_text(d, "News  /  " + data["feed_label"], font(17, True), 270)
        header(d, {"location_name": title}, "Latest headlines", "", now)
        rows = data["headlines"]
        if not rows:
            message = (
                "No recent headlines"
                if any(k in data for k in self.feeds)
                else "News unavailable"
            )
            d.text((240, 165), message, anchor="mm", font=font(19, True), fill=MUTED)
        for i, item in enumerate(rows):
            y = 67 + i * 77
            rounded(d, (18, y, 462, y + 71), 10, PANEL if i % 2 == 0 else PANEL2)
            d.text(
                (32, y + 6),
                f"{i + 1:02}" if "feed_label" in data else fit_text(d, item["label"], font(11, True), 250),
                font=font(11, True),
                fill=CYAN,
            )
            age = age_label(item["age"]) if item["published"] is not None else "Undated"
            if item["stale"]:
                age = "Cached  ·  " + age
            d.text(
                (448, y + 6),
                age,
                font=font(11),
                anchor="ra",
                fill=YELLOW if item["stale"] else MUTED,
            )
            face = font(15, True)
            for j, text in enumerate(lines(d, item["title"], face)):
                d.text((32, y + 23 + j * 20), text, font=face, fill=WHITE)
        if any("demo_label" in item for item in rows):
            d.text(
                (18, 301), "DEMO  ·  SAMPLE HEADLINES", font=font(9, True), fill=MUTED
            )
        return image
