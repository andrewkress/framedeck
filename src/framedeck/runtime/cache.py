import hashlib, json, logging, os
from pathlib import Path
from tempfile import NamedTemporaryFile
from datetime import datetime
from ..contracts import Snapshot
from ..plugins.weather import validate


class Cache:
    def __init__(self, cfg, identity=None, validator=validate):
        self.validate = validator
        w = cfg["plugins"].get("weather", {})
        key = json.dumps(
            identity or [1, w.get("provider"), w.get("latitude"), w.get("longitude")]
        )
        self.path = (
            Path(cfg["cache_dir"]).expanduser()
            / hashlib.sha256(key.encode()).hexdigest()[:24]
        )

    def read(self, source):
        try:
            payload, stamp = json.loads((self.path / source).read_text())
            self.validate(source, payload)
            when = datetime.fromisoformat(stamp)
            if when.tzinfo:
                return Snapshot(payload, when)
        except FileNotFoundError:
            pass
        except Exception:
            logging.warning("Ignoring invalid %s cache", source)

    def write(self, source, snapshot):
        temp = None
        try:
            self.path.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile("w", dir=self.path, delete=False) as f:
                temp = Path(f.name)
                json.dump([snapshot.payload, snapshot.fetched.isoformat()], f)
            os.replace(temp, self.path / source)
        except OSError:
            logging.warning("Cannot persist %s", source)
            if temp:
                try:
                    temp.unlink(missing_ok=True)
                except OSError:
                    pass
