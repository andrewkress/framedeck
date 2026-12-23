import logging
from pathlib import Path
from .config import slide_parts
from .fixtures import DIRECTORY, load_fixture
from .plugins.clock import Clock
from .plugins.system import LinuxMetrics, DemoMetrics, SystemMonitor
from .plugins.yahoo import YahooChart
from .plugins.stocks import StockWatchlist, QuoteFile, TwelveData
from .plugins.crypto import Crypto, CoinGecko
from .plugins.weather import Weather
from .plugins.sports.mlb import MLBStats
from .plugins.sports.scoreboard import Scoreboard
from .plugins.sports.standings import Standings, StandingsProvider
from .plugins.sports.live import LiveGames
from .plugins.sports.nfl import BallDontLieNFL, ESPNNFL
from .plugins.nws import NWS
from .plugins.news import News, FeedProvider
from .plugins.astronomy import Astronomy, SpaceWeather


FACTORIES = {
    "weather": Weather,
    "astronomy": Astronomy,
    "news": News,
    "mlb": Scoreboard,
    "nfl": Scoreboard,
    "standings": Standings,
    "crypto": Crypto,
    "stocks": StockWatchlist,
    "clock": Clock,
    "system": SystemMonitor,
}


class DemoWeather:
    def __init__(self):
        self.data = load_fixture("weather")

    def fetch(self, source, now):
        return {key: self.data[key] for key in (source, "timezone", "station_name")}


def discover(cfg, demo):
    plugins = {}
    providers = {}
    names = {slide_parts(s["id"])[0] for s in cfg["slides"]}
    for name in names - {"live"}:
        try:
            options = {**cfg["plugins"][name], "timezone": cfg["timezone"]}
            plugins[name] = FACTORIES[name](options)
            if name == "astronomy" and plugins[name].space_weather:
                providers[name] = SpaceWeather(demo)
            if name == "stocks":
                if demo:
                    providers[name] = QuoteFile(
                        DIRECTORY / "stocks.json", demo=True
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
            if name == "mlb":
                providers[name] = MLBStats(options, demo)
            if name == "nfl":
                adapter = ESPNNFL if options["provider"] == "espn" else BallDontLieNFL
                providers[name] = adapter(options, demo)
            if name == "news":
                providers[name] = FeedProvider(plugins[name].feeds, demo, plugins[name].per_feed)
            if name == "weather":
                providers[name] = DemoWeather() if demo else NWS(options)
            if name == "system":
                providers[name] = DemoMetrics() if demo else LinuxMetrics(options["disk_path"])
        except Exception as exc:
            plugins.pop(name, None)
            logging.error("%s initialization: %s", name, type(exc).__name__)
    leagues = [plugins[k] for k in ("mlb", "nfl") if k in plugins]
    if "live" in names and leagues:
        plugins["live"] = LiveGames(leagues)
    return plugins, providers
