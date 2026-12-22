from pathlib import Path
from zoneinfo import ZoneInfo
import yaml

VIEWS = {
    "weather": ["current", "hourly", "daily", "alerts"],
    "clock": ["local", "world"],
    "sports": ["scores"],
    "nfl": ["scores"],
    "system": ["summary"],
}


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
    fields(p, "", " ".join(VIEWS))
    for name, settings in p.items():
        check(isinstance(settings, dict), name)
        enabled(settings, name)
    for name, league, provider in [
        ("sports", "MLB", "mlb_stats"),
        ("nfl", "NFL", "balldontlie"),
    ]:
        if name not in p:
            continue
        sport = p[name]
        fields(sport, "league provider team_ids", "enabled")
        check(
            sport["league"] == league and sport["provider"] == provider,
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
    if "weather" in p:
        w = p["weather"]
        fields(w, "provider location_name latitude longitude user_agent", "enabled")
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
    for s in cfg["slides"]:
        fields(
            s, "id duration_seconds refresh_seconds", "visible_when interrupt enabled"
        )
        key = s["id"]
        check(
            key in {f"{k}.{v}" for k in p for v in VIEWS[k]} and key not in seen,
            "slide " + str(key),
        )
        seen.add(key)
        if enabled(s, key) and p[key.split(".")[0]].get("enabled", True):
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
    check(active, "slides (enable at least one slide and its plugin)")
    cfg["slides"] = active
    return cfg
