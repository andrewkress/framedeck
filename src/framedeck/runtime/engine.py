import logging, time, random
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from ..contracts import Snapshot
from ..http import Retry
from ..config import slide_parts
from ..plugins.sports.scoreboard import validate_scores
from ..registry import discover
from ..ui import ImageDraw, alert_icon, deck_dots, font, YELLOW
from .cache import Cache
from .scheduler import Rotation


class Engine:
    def __init__(self, cfg, demo, prepare=lambda image: image):
        self.demo = demo
        self.zone = ZoneInfo(cfg["timezone"])
        self.start = time.monotonic()
        self.prepare = prepare
        self.plugins, self.providers = discover(cfg, demo)
        self.cache = Cache(cfg)
        self.caches = {"weather": self.cache}
        if "stocks" in self.plugins:
            options = cfg["plugins"]["stocks"]
            identity = [
                1,
                options["provider"],
                options.get("file"),
                sorted(options["symbols"]),
                cfg["timezone"],
            ]
            self.caches["stocks"] = Cache(cfg, identity, self.plugins["stocks"].validate)
        if "crypto" in self.plugins:
            options = cfg["plugins"]["crypto"]
            identity = [
                1,
                options["provider"],
                options["currency"],
                sorted(options["assets"]),
                cfg["timezone"],
            ]
            self.caches["crypto"] = Cache(
                cfg, identity, self.plugins["crypto"].validate
            )
        if "astronomy" in self.providers:
            self.caches["astronomy"] = Cache(
                cfg,
                [1, "noaa", "planetary_k_index_1m"],
                self.providers["astronomy"].validate,
            )
        if "standings" in self.plugins:
            self.caches["standings"] = Cache(cfg, [1,"espn","standings"], self.plugins["standings"].validate)
        if "news" in self.plugins:
            self.caches["news"] = Cache(cfg, [1, "news"], self.plugins["news"].validate)
        for name in ("mlb", "nfl"):
            if name not in self.plugins:
                continue
            options = cfg["plugins"][name]
            identity = [
                1,
                options["provider"],
                options["league"],
                options["team_ids"],
                cfg["timezone"],
            ]
            self.caches[name] = Cache(cfg, identity, validate_scores)
        self.owners = {}
        self.views = {}
        self.period = {}
        self.samples = {}
        self.failed = set()
        self.restored = set()
        self.fast_period = {}
        slides = []
        self.jobs = {}
        self.frames = {}
        self.keys = {}
        self.due = {}
        self.attempt = {}
        self.pools = {
            k: ThreadPoolExecutor(1, thread_name_prefix=k)
            for k in [*self.providers, "render"]
        }
        for s in cfg["slides"]:
            name, view = slide_parts(s["id"])
            if name not in self.plugins:
                continue
            plugin = self.plugins[name]
            try:
                pages = (
                    list(plugin.pages(s)) if hasattr(plugin, "pages")
                    else [(s, plugin.sources(view))]
                )
            except Exception as exc:
                logging.error("%s sources: %s", name, type(exc).__name__)
                continue
            for page, sources in pages:
                slides.append(page)
                self.views[page["id"]] = (plugin, view, page, sources)
            for source in dict.fromkeys(x for _, sources in pages for x in sources):
                if name == "live":
                    # Existing league providers own these sources and their caches.
                    self.fast_period[source] = s["refresh_seconds"]
                    continue
                self.owners[source] = name
                self.period[source] = min(
                    self.period.get(source, float("inf")), s["refresh_seconds"]
                )
                self.due[source] = 0
                if not demo and name in self.caches:
                    cached = self.caches[name].read(source)
                    # Older installations stored MLB schedules under "games".
                    if cached is None and source == "mlb_games":
                        old = self.caches[name].read("games")
                        if old:
                            cached = Snapshot({source: old.payload["games"]}, old.fetched)
                    if cached:
                        self.samples[source] = cached
                        self.restored.add(source)

        self.normal_period = self.period.copy()
        self.rotation = Rotation(slides)
        self.positions = {key: i for i, key in enumerate(self.views)}

        # Fixtures are already in memory. Publish them before rendering the first frame.
        if demo:
            for source, period in self.period.items():
                name = self.owners[source]
                self.samples[source] = self.fetch(name, source, self.wall(self.start))
                self.due[source] = self.start + period

    def wall(self, mono):
        if not self.demo:
            return datetime.now(self.zone)
        return (
            datetime.fromisoformat("2026-12-18T14:00:00-06:00")
            + timedelta(seconds=mono - self.start)
        ).astimezone(self.zone)

    def fetch(self, name, source, now):
        payload = self.providers[name].fetch(source, now)
        if name in ("news", "crypto", "stocks"):
            previous = self.samples.get(source)
            payload = self.plugins[name].merge(
                payload,
                previous.payload if previous else {},
            )
        if name in self.caches:
            self.caches[name].validate(source, payload)
        sample = Snapshot(payload, (now if self.demo else datetime.now(timezone.utc)))
        if source == "planetary_kp" and source in self.samples:
            previous = self.samples[source]
            if (
                payload[source]["as_of"]
                < previous.payload[source]["as_of"]
                <= sample.fetched.timestamp()
            ):
                raise ValueError("older Kp estimate")
        if name in self.caches and not self.demo:
            self.caches[name].write(source, sample)
        return sample

    def refresh(self, mono, now):
        for source, period in self.period.items():
            if source in self.jobs:
                future = self.jobs[source]
                if not future.done():
                    continue
                del self.jobs[source]
                delay = period
                try:
                    self.samples[source] = future.result()
                    self.failed.discard(source)
                    self.restored.discard(source)
                    if source in self.fast_period:
                        games = self.samples[source].payload[source]
                        delay = self.normal_period[source]
                        if self.plugins["live"].near_game(source, games, now):
                            delay = min(delay, self.fast_period[source])
                        self.period[source] = delay
                    self.attempt[source] = 0
                except Exception as exc:
                    self.failed.add(source)
                    logging.warning("%s refresh: %s", source, type(exc).__name__)
                    n = self.attempt.get(source, 0)
                    if isinstance(exc, Retry):
                        if n < 2:
                            delay = (2, 8)[n] + random.random()
                            self.attempt[source] = n + 1
                        else:
                            self.attempt[source] = 0
                        delay = max(delay, exc.delay)
                self.due[source] = mono + delay
            if mono >= self.due[source]:
                name = self.owners[source]
                self.jobs[source] = self.pools[name].submit(
                    self.fetch, name, source, now
                )

    def is_stale(self, source, now):
        return source in self.samples and (
            source in self.failed
            or (source in self.fast_period and source in self.restored)
            or now.timestamp() - self.samples[source].fetched.timestamp()
            > self.period[source] + 1
        )

    def alert_color(self, now):
        if "alerts" in self.period:
            return self.plugins["weather"].alert_color(
                self.samples.get("alerts"), now, self.is_stale("alerts", now)
            )

    def render(self, key, samples, stale, now, alert=None, stale_sources=frozenset()):
        plugin, view, s, sources = self.views[key]
        data = {"stale": stale, "stale_sources": stale_sources}
        if samples:
            data["fetched_at"] = min(a.fetched for a in samples).isoformat()
            for a in samples:
                data.update(a.payload)
        state = plugin.state(view, data, now, s)
        if key == "sports.live":
            if not state.visible:
                return state, None
            playing = {league.source for league, _ in data["matches"]}
            data["updated"] = min(
                sample.fetched for sample in samples if playing.intersection(sample.payload)
            ).astimezone(now.tzinfo)
        image = plugin.render(view, data, now)
        if image.mode != "RGB" or image.size != (480, 320):
            raise ValueError("invalid frame")
        if stale and key not in ("astronomy.sky", "news.headlines", "sports.live", "crypto.watchlist", "stocks.watchlist"):
            ImageDraw.Draw(image).text(
                (330, 300), "STALE", anchor="ra", fill=YELLOW, font=font(10, True)
            )
        draw = ImageDraw.Draw(image)
        deck_dots(draw, self.positions[key], len(self.positions))
        if alert:
            alert_icon(draw, alert)
        return state, self.prepare(image)

    def tick(self):
        mono = time.monotonic()
        now = self.wall(mono)
        self.refresh(mono, now)
        alert = self.alert_color(now)
        states = {}
        for key, (_, view, s, sources) in self.views.items():
            samples = tuple(self.samples[x] for x in sources if x in self.samples)
            stale_sources = frozenset(x for x in sources if self.is_stale(x, now))
            cadence = 60 if sources or key == "astronomy.sky" else s["refresh_seconds"]
            stamp = (
                int(now.timestamp() // cadence),
                tuple(a.fetched for a in samples),
                stale_sources,
                alert,
            )
            if key in self.jobs and self.jobs[key].done():
                try:
                    self.frames[key] = self.jobs[key].result()
                except Exception as exc:
                    if key == "sports.live":
                        self.frames.pop(key, None)
                    logging.error("%s render: %s", key, type(exc).__name__)
                del self.jobs[key]
            if key in self.frames:
                state = self.frames[key][0]
                if state.expires <= now.timestamp():
                    del self.frames[key]
                    self.keys.pop(key, None)
                elif key == "sports.live":
                    # Keep a displayed score through a routine re-render, but drop
                    # it on stale data or once its replacement fails to render.
                    if self.keys[key][2] == stale_sources:
                        states[key] = state
                elif key != "weather.alerts" or self.keys[key][1:] == stamp[1:]:
                    states[key] = state
            if self.keys.get(key) != stamp and key not in self.jobs:
                if key in ("weather.alerts", "sports.live") and key not in states:
                    self.frames.pop(key, None)
                self.keys[key] = stamp
                self.jobs[key] = self.pools["render"].submit(
                    self.render, key, samples, bool(stale_sources), now, alert,
                    stale_sources=stale_sources,
                )

        selected = self.rotation.select(mono, states)
        return self.frames[selected][1] if selected else None

    def close(self):
        for pool in self.pools.values():
            pool.shutdown(wait=False, cancel_futures=True)
