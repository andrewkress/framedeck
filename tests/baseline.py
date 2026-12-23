"""Regenerate reviewed reference images explicitly from the read-only original."""

from pathlib import Path
from datetime import datetime
import runpy, json, os, time

os.environ["TZ"] = "America/Chicago"
time.tzset()
root = Path(__file__).resolve().parents[1]
legacy = runpy.run_path(str(root / "legacy/weather_dashboard.py"))
now = datetime.fromisoformat("2026-12-18T14:00:00-06:00")
data = legacy["demo_data"]()
for i, period in enumerate(data["daily"]):
    if not period["isDaytime"]:
        period["startTime"] = data["daily"][i - 1]["startTime"].replace("T06", "T18")
data["fetched_at"] = data["hourly"][0]["startTime"] = now.isoformat()
(root / "src/framedeck/fixtures/weather.json").write_text(json.dumps(data, indent=2) + "\n")
for i, page in enumerate(["current", "hourly", "daily", "alerts", "warnings"]):
    if i == 4:
        data["alerts"] = [
            {"properties": {"event": "Winter Storm Warning", "severity": s}}
            for s in ["Severe", "Moderate", "Minor", "Extreme"]
        ]
    legacy["render"](
        data,
        {"location_name": "Chicago", "timezone": "America/Chicago"},
        min(i, 3),
        now,
    ).save(root / f"tests/golden/{page}.png")
