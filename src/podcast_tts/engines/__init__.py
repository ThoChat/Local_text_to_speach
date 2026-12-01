"""Engine registry. To add a backend: subclass Engine and add a factory here."""

from __future__ import annotations

from collections.abc import Callable

from ..errors import PodcastError
from .base import Engine


def _kokoro(variant: str | None) -> Engine:
    from .kokoro import KokoroEngine

    return KokoroEngine(variant=variant)


def _say(variant: str | None) -> Engine:
    from .macos_say import SayEngine

    return SayEngine(variant=variant)


ENGINES: dict[str, Callable[[str | None], Engine]] = {
    "kokoro": _kokoro,
    "say": _say,
}


def create(name: str, variant: str | None = None) -> Engine:
    try:
        factory = ENGINES[name]
    except KeyError:
        raise PodcastError(f"unknown engine {name!r} (available: {', '.join(ENGINES)})") from None
    return factory(variant)


__all__ = ["ENGINES", "Engine", "create"]
