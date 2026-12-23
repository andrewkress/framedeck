"""CoinGecko prices keyed by unique coin ID, independent of ticker labels."""

import json
import math
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from ..contracts import State
from ..http import JsonClient, Retry
from ..ui import BG, MUTED, Image, ImageDraw, font, header
from ..ui.quotes import QuoteCard, draw_quotes

ORIGIN = "https://api.coingecko.com"


def number(value):
    return type(value) in (float, int) and math.isfinite(value)


def validate_row(row):
    if not number(row["price"]) or row["price"] < 0:
        raise ValueError("invalid price")
    if row["change"] is not None and not number(row["change"]):
        raise ValueError("invalid change")
    if type(row["timestamp"]) is not int or row["timestamp"] <= 0:
        raise ValueError("invalid quote time")
    datetime.fromtimestamp(row["timestamp"], timezone.utc)
    if type(row["stale"]) is not bool:
        raise ValueError("invalid freshness")


class CoinGecko:
    def __init__(self, options, demo=False):
        self.currency = options["currency"]
        self.ids = list(options["assets"])
        self.client = None if demo else JsonClient(ORIGIN)
        if demo:
            self.fixture = json.loads(
                Path(__file__).resolve().parents[1].joinpath("crypto.json").read_text()
            )

    def fetch(self, source, now):
        if self.client is None:
            raw = self.fixture
        else:
            key = os.getenv("COINGECKO_DEMO_API_KEY", "").strip()
            self.client.deadline = time.monotonic() + 30
            try:
                raw = self.client.get(
                    ORIGIN + "/api/v3/simple/price",
                    params={
                        "ids": ",".join(self.ids),
                        "vs_currencies": self.currency,
                        "include_24hr_change": "true",
                        "include_last_updated_at": "true",
                        "precision": "full",
                    },
                    headers={"x-cg-demo-api-key": key} if key else {},
                    allow_redirects=False,
                )
            except Retry as exc:
                raise Retry(max(60, exc.delay)) from exc

        if not isinstance(raw, dict):
            raise ValueError("invalid price response")
        rows = {}
        for asset in self.ids:
            item = raw.get(asset)
            if not isinstance(item, dict):
                continue
            row = dict(
                price=item.get(self.currency),
                change=item.get(self.currency + "_24h_change"),
                timestamp=item.get("last_updated_at"),
                stale=False,
            )
            try:
                validate_row(row)
                if self.client is not None and row["timestamp"] > now.timestamp() + 60:
                    continue
            except (ValueError, OverflowError, OSError):
                continue
            rows[asset] = row
        if not rows and self.client is not None:
            raise ValueError("no usable prices")
        return {source: rows, "currency": self.currency}


def price_label(price):
    if price == 0 or 1 <= price < 1_000_000:
        return f"{price:,.2f}"
    return f"{price:.5g}"


class Crypto:
    def __init__(self, options):
        self.assets = options["assets"]
        self.currency = options["currency"]

    def sources(self, view):
        return ("crypto_prices",)

    def state(self, view, data, now, slide):
        return State()

    def validate(self, source, data):
        rows = data[source]
        if (
            data["currency"] != self.currency
            or not isinstance(rows, dict)
            or not rows.keys() <= self.assets.keys()
        ):
            raise ValueError("wrong crypto watchlist")
        for row in rows.values():
            validate_row(row)

    def merge(self, payload, previous):
        """Retain per-asset timestamps across partial or out-of-order batches."""
        rows = dict(payload["crypto_prices"])
        for asset, old in previous.get("crypto_prices", {}).items():
            if asset not in rows or rows[asset]["timestamp"] < old["timestamp"]:
                rows[asset] = dict(old, stale=True)
        if rows and all(row["stale"] for row in rows.values()):
            raise ValueError("no current prices")
        return {**payload, "crypto_prices": rows}

    def render(self, view, data, now):
        image = Image.new("RGB", (480, 320), BG)
        d = ImageDraw.Draw(image)
        header(d, {"location_name": "Crypto watchlist"}, "", "", now)
        cards = []
        for asset, ticker in self.assets.items():
            name = asset.replace("-", " ").title()
            row = data.get("crypto_prices", {}).get(asset)
            if not row:
                cards.append(QuoteCard(ticker, name, self.currency.upper()))
                continue
            stale = row["stale"] or data.get("stale") or now.timestamp() - row["timestamp"] > 900
            cards.append(QuoteCard(
                ticker, name, self.currency.upper(),
                price=price_label(row["price"]),
                change=row["change"],
                timestamp=datetime.fromtimestamp(row["timestamp"], now.tzinfo),
                status="Stale" if stale else "",
                warning=bool(stale),
            ))
        draw_quotes(d, cards, now.date(), "24H")
        d.text((18, 300), "Data provided by CoinGecko", font=font(9, True), fill=MUTED)
        return image
