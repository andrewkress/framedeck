import json, logging
from pathlib import Path
from .plugins.local import Linux, Local
from .plugins.yahoo import YahooChart
from .plugins.stocks import Watchlist, QuoteFile, TwelveData
from .plugins.crypto import Crypto, CoinGecko
from .plugins.weather import Weather
from .plugins.sports import MLB, Sports
from .plugins.standings import Standings, StandingsProvider
from .plugins.live import LiveGames
from .plugins.nfl import NFL, ESPN
from .plugins.nws import NWS
from .plugins.news import News, FeedProvider
from .plugins.astronomy import Astronomy, SpaceWeather


class Demo:
    def __init__(self):
        self.data = json.loads(Path(__file__).with_name("demo.json").read_text())

    def fetch(self, source, now):
        if source == "metrics":
            return {"metrics": dict(cpu=23, memory=47, disk=36, temp=52, uptime=201660)}
        return {key: self.data[key] for key in (source, "timezone", "station_name")}


def discover(cfg, demo):
    plugins = {}
    providers = {}
    names = {s["id"].split(".")[0] for s in cfg["slides"]}
    for name in names - {"live"}:
        try:
            options = {**cfg["plugins"][name], "timezone": cfg["timezone"]}
            factory = {
                "stocks": Watchlist,
                "crypto": Crypto,
                "weather": Weather,
                "clock": Local,
                "system": Local,
                "astronomy": Astronomy,
                "news": News,
                "sports": Sports,
                "nfl": Sports,
                "standings": Standings,
            }[name]
            plugins[name] = factory(options)
            if name == "astronomy" and plugins[name].space_weather:
                providers[name] = SpaceWeather(demo)
            if name == "stocks":
                if demo:
                    providers[name] = QuoteFile(
                        Path(__file__).with_name("stocks.json"), demo=True
                    )
                elif options["provider"] == "yahoo_chart":
                    providers[name] = YahooChart(options["symbols"])
                elif options["provider"] == "file":
                    providers[name] = QuoteFile(Path(options["file"]).expanduser())
                else:
                    providers[name] = TwelveData(options["symbols"])
            if name == "crypto":
                providers[name] = CoinGecko(options, demo)
            if name == "standings":
                providers[name] = StandingsProvider(demo)
            if name == "sports":
                providers[name] = MLB(options, demo)
            if name == "nfl":
                adapter = ESPN if options["provider"] == "espn" else NFL
                providers[name] = adapter(options, demo)
            if name == "news":
                providers[name] = FeedProvider(plugins[name].feeds, demo, plugins[name].per_feed)
            if name == "weather":
                providers[name] = Demo() if demo else NWS(options)
            if name == "system":
                providers[name] = Demo() if demo else Linux(options["disk_path"])
        except Exception as exc:
            plugins.pop(name, None)
            logging.error("%s initialization: %s", name, type(exc).__name__)
    leagues = [plugins[k] for k in ("sports", "nfl") if k in plugins]
    if "live" in names and leagues:
        plugins["live"] = LiveGames(leagues)
    return plugins, providers
