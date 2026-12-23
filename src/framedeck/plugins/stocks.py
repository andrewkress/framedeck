"""Exchange-qualified quotes and adaptive watchlist cards."""

import json
import math
import os
import re
import time
from datetime import datetime, timezone

from ..contracts import State
from ..http import JsonClient, Retry
from ..ui import BG, MUTED, Image, ImageDraw, font, header
from ..ui.quotes import QuoteCard, draw_quotes

ORIGIN = "https://api.twelvedata.com"


class MissingQuoteKey(Exception):
    """Set TWELVE_DATA_API_KEY outside the dashboard configuration."""


def number(value):
    if isinstance(value, bool):
        raise ValueError("invalid price")
    result = float(value)
    if not math.isfinite(result) or result < 0 or result > 1e15:
        raise ValueError("invalid price")
    return result


def quote(raw):
    price = number(raw["price"])
    previous = raw.get("previous_close")
    if previous not in (None, ""):
        previous = number(previous) or None
    else:
        previous = None
    instant = datetime.fromisoformat(raw["as_of"])
    currency = raw["currency"]
    session = raw.get("session", "unknown")
    delayed = raw.get("delayed")
    if not instant.tzinfo or not re.fullmatch("[A-Z]{3}", currency):
        raise ValueError("invalid currency or quote time")
    if session not in ("open", "closed", "unknown") or (
        delayed is not None and type(delayed) is not bool
    ):
        raise ValueError("invalid market status")
    return dict(
        price=price,
        previous_close=previous,
        as_of=instant.astimezone(timezone.utc).isoformat(),
        currency=currency,
        session=session,
        delayed=delayed,
    )


def validate_quotes(source, data):
    rows = data[source]
    if not isinstance(rows, dict) or len(rows) > 4:
        raise ValueError("invalid watchlist")
    for row in rows.values():
        if type(row["stale"]) is not bool or row != dict(
            quote(row), stale=row["stale"]
        ):
            raise ValueError("invalid cached quote")


def merge_quotes(symbols, payload, previous):
    """Never replace a valid row with a missing, malformed or older quote."""
    fresh = payload["quotes"]
    if not isinstance(fresh, dict):
        raise ValueError("invalid response")
    rows = {}
    for key in symbols:
        old = previous.get("quotes", {}).get(key)
        try:
            row = quote(fresh[key])
            if "requested_at" in payload and (
                datetime.fromisoformat(row["as_of"]).timestamp() > payload["requested_at"] + 60
            ):
                raise ValueError("future quote")
            if old and datetime.fromisoformat(row["as_of"]) < datetime.fromisoformat(
                old["as_of"]
            ):
                raise ValueError("out-of-order quote")
            rows[key] = dict(row, stale=False)
        except (ValueError, TypeError, KeyError, OverflowError):
            if old:
                rows[key] = dict(old, stale=True)
    if not any(not r["stale"] for r in rows.values()) and not payload.get("demo"):
        raise ValueError("no usable quotes")
    return {"quotes": rows}


def change(row):
    previous = row["previous_close"]
    if not previous:
        return None
    result = 100 * (row["price"] - previous) / previous
    return result if math.isfinite(result) else None


class QuoteFile:
    def __init__(self, path, demo=False):
        self.path = path
        self.demo = demo

    def fetch(self, source, now):
        with self.path.open("rb") as stream:
            raw = stream.read(65537)
        if len(raw) > 65536:
            raise ValueError("quote file too large")
        return {source: json.loads(raw), "demo": self.demo, "requested_at": now.timestamp()}


def twelve_rows(response):
    """Match by the exchange reported in each quote, never by ticker alone."""
    if not isinstance(response, dict):
        raise ValueError("invalid quote response")
    entries = (
        [response] if "symbol" in response or "code" in response else response.values()
    )
    rows = {}
    for item in entries:
        if not isinstance(item, dict):
            continue
        if str(item.get("code")) == "429":
            raise Retry(60)
        try:
            key = f"{item['symbol']}:{item['exchange']}".upper()
            stamp = datetime.fromtimestamp(item["last_quote_at"], timezone.utc)
            is_open = item.get("is_market_open")
            rows[key] = dict(
                price=item["close"],
                currency=item["currency"],
                previous_close=item.get("previous_close"),
                as_of=stamp.isoformat(),
                session=(
                    "open"
                    if is_open is True
                    else "closed" if is_open is False else "unknown"
                ),
                delayed=item.get("is_delayed"),
            )
        except (KeyError, TypeError, ValueError, OverflowError, OSError):
            continue
    return rows


class TwelveData:
    def __init__(self, symbols):
        self.symbols = symbols
        self.client = JsonClient(ORIGIN)

    def fetch(self, source, now):
        key = os.getenv("TWELVE_DATA_API_KEY", "").strip()
        if not key:
            raise MissingQuoteKey()
        self.client.deadline = time.monotonic() + 30
        try:
            response = self.client.get(
                ORIGIN + "/quote",
                allow_redirects=False,
                params={"symbol": ",".join(self.symbols)},
                headers={"Authorization": "apikey " + key},
            )
        except Retry as error:
            # A batch costs one credit per symbol even when sent as one request.
            raise Retry(max(60, error.delay)) from error
        return {source: twelve_rows(response), "requested_at": now.timestamp()}


class StockWatchlist:
    def __init__(self, options):
        self.symbols = options["symbols"]

    def sources(self, view):
        return ("quotes",)

    def state(self, view, data, now, slide):
        return State()

    def merge(self, payload, previous):
        return merge_quotes(self.symbols, payload, previous)

    def validate(self, source, data):
        validate_quotes(source, data)
        if not data[source].keys() <= set(self.symbols):
            raise ValueError("unexpected stock symbol")

    def render(self, view, data, now):
        image = Image.new("RGB", (480, 320), BG)
        draw = ImageDraw.Draw(image)
        header(draw, {"location_name": "Stock watchlist"}, "", "", now)
        cards = []
        for key in self.symbols:
            if key in ("^DJI", "^GSPC"):
                ticker = "Dow" if key == "^DJI" else "S&P 500"
                exchange = "Index"
            else:
                ticker, exchange = key.split(":")
            row = data.get("quotes", {}).get(key)
            if not row:
                cards.append(QuoteCard(ticker, exchange, ""))
                continue
            stamp = datetime.fromisoformat(row["as_of"]).astimezone(now.tzinfo)
            stale = (
                row["stale"] or data.get("stale")
                or (row["session"] == "open" and stamp.date() < now.date())
            )
            status = row["session"].title()
            if stale:
                status = "Stale"
            elif row["delayed"]:
                status = "Delayed"
            price = row["price"]
            label = f"{price:,.2f}" if price == 0 or 1 <= price < 1e6 else f"{price:.5g}"
            cards.append(QuoteCard(
                ticker, exchange, "PTS" if key.startswith("^") else row["currency"], price=label,
                change=change(row), timestamp=stamp, status=status,
                warning=bool(stale or row["delayed"]),
            ))
        draw_quotes(draw, cards, now.date(), "DAY")
        draw.text((18, 301), "VS PREVIOUS CLOSE", font=font(9, True), fill=MUTED)
        draw.text((440, 301), "MAY BE DELAYED", font=font(9, True), anchor="ra", fill=MUTED)
        return image
