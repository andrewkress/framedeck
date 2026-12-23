import time, json
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import requests


class Retry(Exception):
    def __init__(self, delay=0):
        self.delay = delay


class JsonClient:
    def __init__(self, origin):
        self.origin = origin
        self.session = requests.Session()

    def get(self, url, **kwargs):
        if not url.startswith(self.origin + "/"):
            raise ValueError("unexpected endpoint")
        if time.monotonic() >= self.deadline:
            raise Retry()
        try:
            with self.session.get(url, timeout=(3, 10), stream=True, **kwargs) as r:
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
