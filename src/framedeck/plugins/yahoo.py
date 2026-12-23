"""Optional unofficial chart adapter for US listings and two benchmark indexes."""

import time
from datetime import datetime, timezone
from urllib.parse import quote

from ..http import JsonClient, Retry

ORIGIN = "https://query1.finance.yahoo.com"
EXCHANGES = {"NASDAQ": {"NMS", "NGM", "NCM", "NASDAQ"}, "NYSE": {"NYQ", "NYSE"}}


def chart_quote(key, response, now):
    meta = response["chart"]["result"][0]["meta"]
    symbol, _, exchange = key.partition(":")
    if meta["symbol"] != symbol:
        raise ValueError("unexpected ticker")
    if symbol.startswith("^"):
        if meta["instrumentType"] != "INDEX":
            raise ValueError("expected an index")
    elif meta["exchangeName"] not in EXCHANGES[exchange]:
        raise ValueError("unexpected exchange")
    regular = meta.get("currentTradingPeriod", {}).get("regular", {})
    session = "unknown"
    if "start" in regular and "end" in regular:
        session = "open" if regular["start"] <= now.timestamp() < regular["end"] else "closed"
    return dict(
        price=meta["regularMarketPrice"],
        previous_close=meta.get("chartPreviousClose"),
        currency=meta["currency"],
        as_of=datetime.fromtimestamp(meta["regularMarketTime"], timezone.utc).isoformat(),
        session=session,
    )


class YahooChart:
    def __init__(self, symbols):
        self.symbols = symbols
        self.client = JsonClient(ORIGIN)

    def fetch(self, source, now):
        rows = {}
        self.client.deadline = time.monotonic() + 30
        for key in self.symbols:
            symbol = quote(key.partition(":")[0], safe="")
            try:
                response = self.client.get(
                    f"{ORIGIN}/v8/finance/chart/{symbol}",
                    params={"range": "1d", "interval": "1d"},
                    headers={"User-Agent": "FrameDeck/0.1"},
                    allow_redirects=False,
                )
                rows[key] = chart_quote(key, response, now)
            except Retry as exc:
                # Stop immediately on throttling. Defer the whole batch to honor Retry-After.
                raise Retry(max(60, exc.delay)) from exc
            except (ValueError, TypeError, KeyError, IndexError, OverflowError, OSError):
                continue
        return {source: rows, "requested_at": now.timestamp()}
