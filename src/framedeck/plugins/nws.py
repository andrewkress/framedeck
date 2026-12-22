import time
from zoneinfo import ZoneInfo
import requests
from ..http import JsonClient, Retry

API = "https://api.weather.gov"


class NWS(JsonClient):
    def __init__(self, cfg):
        self.point = f"{cfg['latitude']:.4f},{cfg['longitude']:.4f}"
        super().__init__(API)
        self.session.headers.update(
            {"User-Agent": cfg["user_agent"], "Accept": "application/geo+json"}
        )
        self.until = 0

    def fetch(self, source, now):
        self.deadline = time.monotonic() + 45
        if source == "alerts":
            return {
                "alerts": self.get(f"{API}/alerts/active?point={self.point}")[
                    "features"
                ]
            }
        if time.monotonic() >= self.until:
            props = self.get(f"{API}/points/{self.point}")["properties"]
            ZoneInfo(props["timeZone"])
            self.props = props
            self.until = time.monotonic() + 3600
        p = self.props
        if source == "observation":
            for station in self.get(p["observationStations"])["features"][:6]:
                sid = station["properties"].get("stationIdentifier")
                if not sid:
                    continue
                try:
                    obs = self.get(f"{API}/stations/{sid}/observations/latest")[
                        "properties"
                    ]
                except requests.HTTPError:
                    continue
                except Retry as exc:
                    if exc.delay:
                        raise
                    continue
                if (obs.get("temperature") or {}).get("value") is not None:
                    return {"observation": obs, "station_name": sid}
            raise Retry()
        key, limit = ("forecastHourly", 36) if source == "hourly" else ("forecast", 10)
        return {
            source: self.get(p[key])["properties"]["periods"][:limit],
            "timezone": p["timeZone"],
        }
