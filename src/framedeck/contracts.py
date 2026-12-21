from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from PIL import Image


@dataclass(frozen=True)
class Snapshot:
    payload: dict
    fetched: datetime


@dataclass(frozen=True)
class State:
    visible: bool = True
    events: tuple = ()
    expires: float = float("inf")


class Provider(Protocol):
    def fetch(self, source: str, now: datetime) -> dict: ...


class Plugin(Protocol):
    def sources(self, view: str) -> tuple[str, ...]: ...
    def state(self, view, data, now, slide) -> State: ...
    def render(self, view, data, now) -> Image.Image: ...
