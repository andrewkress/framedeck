import re
from urllib.parse import urlsplit
from pathlib import Path
from zoneinfo import ZoneInfo
import yaml

VIEWS = {
    "weather": ("current", "hourly", "daily", "alerts"),
    "astronomy": ("sky",),
    "news": ("headlines",),
    "sports": ("mlb", "nfl", "live", "standings"),
    "crypto": ("watchlist",),
    "stocks": ("watchlist",),
    "clock": ("local", "world"),
    "system": ("summary",),
}

LEGACY_SLIDES = {
    "sports.scores": "sports.mlb",
    "nfl.scores": "sports.nfl",
    "live.games": "sports.live",
    "standings.table": "sports.standings",
}


def slide_parts(key):
    """Route sports.<feature> to its own plugin, preserving the public slide ID."""
    name, view = key.split(".")
    if name == "sports":
        return view, view
    return name, view


def check(condition, path):
    if not condition:
        raise ValueError(f"Invalid {path}")


def fields(obj, required, optional=""):
    check(
        isinstance(obj, dict)
        and set(required.split())
        <= obj.keys()
        <= set((required + " " + optional).split()),
        "keys, expected " + required + " (optional " + optional + ")",
    )


def positive(x):
    return type(x) is int and x > 0


def enabled(settings, path):
    flag = settings.get("enabled", True)
    check(type(flag) is bool, path + ".enabled (use true or false)")
    return flag


def normalize_sports(plugins):
    """Expand grouped settings into the existing provider and cache namespaces."""
    group = plugins.get("sports")
    if not isinstance(group, dict):
        return
    del plugins["sports"]
    if "league" in group:
        plugins["mlb"] = group
        return
    fields(group, "", "enabled " + " ".join(VIEWS["sports"]))
    check(group.keys() & {"mlb", "nfl", "standings"}, "sports (configure mlb, nfl or standings)")
    master = enabled(group, "sports")
    for key in VIEWS["sports"]:
        if key not in group:
            continue
        check(key not in plugins, f"duplicate {key} configuration")
        settings = group[key]
        check(isinstance(settings, dict), "sports." + key)
        active = enabled(settings, "sports." + key)
        plugins[key] = dict(settings, enabled=master and active)
        if key in ("mlb", "nfl"):
            check("league" not in settings, f"sports.{key} already identifies the league")
            plugins[key]["league"] = key.upper()


def load(path):
    cfg = yaml.safe_load(Path(path).read_text())
    fields(cfg, "version timezone theme display cache_dir plugins slides")
    check(cfg["version"] == 1 and cfg["theme"] == "legacy", "version or theme")
    ZoneInfo(cfg["timezone"])
    d = cfg["display"]
    fields(d, "backend device width height format")
    check(
        (d["width"], d["height"], d["format"]) == (480, 320, "rgb565")
        and d["backend"] in ["framebuffer", "preview"],
        "display",
    )
    check(isinstance(cfg["cache_dir"], str) and isinstance(d["device"], str), "paths")
    p = cfg["plugins"]
    fields(p, "", "nfl live standings " + " ".join(VIEWS))
    normalize_sports(p)
    for name, settings in p.items():
        check(isinstance(settings, dict), name)
        enabled(settings, name)
    if "standings" in p:
        from .plugins.sports.standings import GROUPS

        settings = p["standings"]
        fields(settings, "groups", "enabled show_all")
        check(type(settings.get("show_all", False)) is bool, "standings.show_all")
        groups = settings["groups"]
        check(
            isinstance(groups, list) and 1 <= len(groups) <= len(GROUPS),
            "standings.groups",
        )
        valid = {name.casefold(): name for name in GROUPS}
        seen_groups = set()
        normalized = []
        for entry in groups:
            entry = {"group": entry} if isinstance(entry, str) else entry
            fields(entry, "group", "enabled show_all duration_seconds")
            enabled(entry, "standings group")
            check(
                type(entry.get("show_all", False)) is bool, "standings group show_all"
            )
            check(
                positive(entry.get("duration_seconds", 15)), "standings group duration"
            )
            name = entry["group"]
            check(isinstance(name, str), "standings group name")
            name = valid.get(name.strip().casefold())
            check(
                name and name not in seen_groups, "unknown or duplicate standings group"
            )
            seen_groups.add(name)
            normalized.append(dict(entry, group=name))
        settings["groups"] = normalized
    if "live" in p:
        fields(p["live"], "", "enabled")
    if "astronomy" in p:
        sky = p["astronomy"]
        fields(sky, "", "enabled latitude longitude location_name space_weather")
        if "latitude" not in sky and "longitude" not in sky:
            for k in ("latitude", "longitude", "location_name"):
                if k in p.get("weather", {}):
                    sky.setdefault(k, p["weather"][k])
        for k, limit in (("latitude", 90), ("longitude", 180)):
            check(
                type(sky.get(k)) in (float, int) and -limit <= sky[k] <= limit,
                "astronomy." + k,
            )
        label = sky.setdefault("location_name", "Local sky")
        check(
            isinstance(label, str) and label.strip() and label.isprintable(),
            "astronomy.location_name",
        )
        kp = sky.setdefault("space_weather", {})
        fields(kp, "", "enabled max_age_minutes")
        enabled(kp, "astronomy.space_weather")
        check(
            positive(kp.get("max_age_minutes", 15)),
            "astronomy.space_weather.max_age_minutes",
        )
    if "news" in p:
        news = p["news"]
        fields(news, "feeds", "enabled max_age_hours layout")
        check(news.get("layout", "combined") in ("combined", "per_feed"), "news.layout")
        check(positive(news.get("max_age_hours", 72)), "news.max_age_hours")
        feeds = news["feeds"]
        check(
            isinstance(feeds, list) and 1 <= len(feeds) <= 8,
            "news.feeds (one to eight)",
        )
        seen_urls = set()
        for feed in feeds:
            fields(feed, "label url", "enabled")
            enabled(feed, "news feed")
            label, url = feed["label"], feed["url"]
            check(
                isinstance(label, str)
                and label.strip()
                and label.isprintable()
                and len(label) <= 40,
                "news feed label",
            )
            check(
                isinstance(url, str)
                and len(url) <= 2048
                and not any(c.isspace() for c in url),
                "news feed URL",
            )
            parts = urlsplit(url)
            check(
                parts.scheme == "https"
                and parts.hostname
                and parts.username is None
                and not parts.fragment
                and url not in seen_urls,
                "unique HTTPS news feed URL",
            )
            seen_urls.add(url)
    for name, league, providers in [
        ("mlb", "MLB", ("mlb_stats",)),
        ("nfl", "NFL", ("espn", "balldontlie")),
    ]:
        if name not in p:
            continue
        sport = p[name]
        fields(sport, "league provider team_ids", "enabled")
        check(
            sport["league"] == league and sport["provider"] in providers,
            f"{name} provider or league",
        )
        ids = sport["team_ids"]
        check(
            isinstance(ids, list)
            and 1 <= len(ids) <= 3
            and all(positive(i) for i in ids)
            and len(set(ids)) == len(ids),
            f"{name}.team_ids (one to three distinct positive integers)",
        )
    if "stocks" in p:
        stocks = p["stocks"]
        fields(stocks, "provider symbols", "enabled file")
        check(stocks["provider"] in ("twelve_data", "file", "yahoo_chart"), "stocks.provider")
        if stocks["provider"] == "file":
            check(
                isinstance(stocks.get("file"), str) and stocks["file"].strip(),
                "stocks.file",
            )
        symbols = stocks["symbols"]
        check(
            isinstance(symbols, list)
            and 1 <= len(symbols) <= 4
            and all(
                isinstance(k, str)
                and (
                    (stocks["provider"] != "twelve_data" and k in ("^DJI", "^GSPC"))
                    or (
                        re.fullmatch(r"[A-Z0-9][A-Z0-9.-]{0,11}:[A-Z0-9]{1,12}", k)
                        and (stocks["provider"] != "yahoo_chart" or k.endswith((":NASDAQ", ":NYSE")))
                    )
                )
                for k in symbols
            )
            and len(set(symbols)) == len(symbols),
            "stocks.symbols (one to four unique supported listings or indexes)",
        )
    if "crypto" in p:
        crypto = p["crypto"]
        fields(crypto, "provider assets currency", "enabled")
        check(crypto["provider"] == "coingecko", "crypto.provider")
        currency = crypto["currency"]
        check(
            isinstance(currency, str) and re.fullmatch("[a-zA-Z]{2,6}", currency),
            "crypto.currency",
        )
        crypto["currency"] = currency.lower()
        assets = crypto["assets"]
        check(
            isinstance(assets, dict) and 1 <= len(assets) <= 4,
            "crypto.assets (one to four CoinGecko IDs)",
        )
        for asset, ticker in assets.items():
            check(
                isinstance(asset, str)
                and re.fullmatch("[a-z0-9][a-z0-9._-]{0,79}", asset),
                "crypto asset ID",
            )
            check(
                isinstance(ticker, str) and re.fullmatch("[A-Z0-9.-]{1,10}", ticker),
                "crypto ticker",
            )
    if "weather" in p:
        w = p["weather"]
        fields(
            w,
            "provider location_name latitude longitude user_agent",
            "enabled alert_icon",
        )
        check(type(w.get("alert_icon", True)) is bool, "weather.alert_icon")
        check(
            w["provider"] == "nws"
            and -90 <= w["latitude"] <= 90
            and -180 <= w["longitude"] <= 180,
            "weather provider or coordinates",
        )
        check(
            all(
                isinstance(w[k], str) and w[k].strip()
                for k in ["location_name", "user_agent"]
            ),
            "weather labels",
        )
    if "clock" in p:
        fields(p["clock"], "world_zones", "enabled")
        zones = p["clock"]["world_zones"]
        check(
            isinstance(zones, list) and 1 <= len(zones) <= 4,
            "world_zones (maximum four)",
        )
        for zone in zones:
            ZoneInfo(zone)
    if "system" in p:
        fields(p["system"], "disk_path", "enabled")
        check(isinstance(p["system"]["disk_path"], str), "disk_path")
    active = []
    seen = set()
    check(isinstance(cfg["slides"], list) and cfg["slides"], "slides")
    valid_slides = {f"{name}.{view}" for name, views in VIEWS.items() for view in views}
    for s in cfg["slides"]:
        fields(
            s, "id duration_seconds refresh_seconds", "visible_when interrupt enabled"
        )
        # Normalize before duplicate checks.
        key = s["id"]
        check(isinstance(key, str), "slide id")
        key = s["id"] = LEGACY_SLIDES.get(key, key)
        check(
            key in valid_slides and slide_parts(key)[0] in p and key not in seen,
            "slide " + str(key),
        )
        seen.add(key)
        if enabled(s, key) and p[slide_parts(key)[0]].get("enabled", True):
            if key == "sports.standings":
                check(
                    any(g.get("enabled", True) for g in p["standings"]["groups"]),
                    "standings (enable at least one group)",
                )
            if key == "news.headlines":
                check(
                    any(feed.get("enabled", True) for feed in p["news"]["feeds"]),
                    "news (enable at least one feed)",
                )
            active.append(s)
        check(
            positive(s["duration_seconds"]) and positive(s["refresh_seconds"]),
            key + " timing",
        )
        check(
            s.get("visible_when", "always") == "always"
            or key == "weather.alerts"
            and s["visible_when"] == "active_alerts",
            key + " visibility",
        )
        if "interrupt" in s:
            i = s["interrupt"]
            fields(i, "priority severity")
            check(
                key == "weather.alerts"
                and positive(i["priority"])
                and isinstance(i["severity"], list)
                and i["severity"]
                and set(i["severity"])
                <= set("Extreme Severe Moderate Minor Unknown".split()),
                key + " interrupt",
            )
    if not any(s["id"] in ("sports.mlb", "sports.nfl") for s in active):
        active = [s for s in active if s["id"] != "sports.live"]
    check(active, "slides (enable at least one slide and its plugin)")
    cfg["slides"] = active
    return cfg
