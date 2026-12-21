import time, json
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo
import requests

API = "https://api.weather.gov"


class Retry(Exception):
    def __init__(self, delay=0):
        self.delay = delay


class NWS:
    def __init__(self, cfg):
        self.point = f"{cfg['latitude']:.4f},{cfg['longitude']:.4f}"
        self.session = requests.Session()
        self.session.headers.update(
            {"User-Agent": cfg["user_agent"], "Accept": "application/geo+json"}
        )
        self.until = 0

    def get(self, url):
        if not url.startswith(API + "/"):
            raise ValueError("unexpected endpoint")
        if time.monotonic() >= self.deadline:
            raise Retry()
        try:
            with self.session.get(url, timeout=(3, 10), stream=True) as r:
                if r.status_code in (408, 429) or r.status_code >= 500:
                    after = r.headers.get("Retry-After", "0")
                    try:
                        delay = (
                            int(after)
                            if after.isdigit()
                            else (
                                parsedate_to_datetime(after)
                                - datetime.now(timezone.utc)
                            ).total_seconds()
                        )
                    except (TypeError, ValueError, OverflowError):
                        delay = 0
                    raise Retry(delay)
                r.raise_for_status()
                buf = bytearray()
                for chunk in r.iter_content(32768):
                    if time.monotonic() >= self.deadline:
                        raise Retry()
                    buf.extend(chunk)
                    if len(buf) > 4000000:
                        raise ValueError("response too large")
                return json.loads(buf)
        except (
            requests.Timeout,
            requests.ConnectionError,
            requests.exceptions.ChunkedEncodingError,
        ) as exc:
            raise Retry() from exc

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
