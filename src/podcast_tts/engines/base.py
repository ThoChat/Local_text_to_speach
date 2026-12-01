from __future__ import annotations

from abc import ABC, abstractmethod
from typing import ClassVar

import numpy as np


class Engine(ABC):
    """A text-to-speech backend: text + voice in, mono float32 samples out."""

    name: ClassVar[str]
    sample_rate: ClassVar[int]

    @property
    @abstractmethod
    def identity(self) -> str:
        """Part of every cache key: must change whenever the same input could sound different
        (another model file, another library version)."""

    @abstractmethod
    def voices(self) -> list[str]:
        """Voice names accepted by synthesize()."""

    @abstractmethod
    def synthesize(self, text: str, voice: str, speed: float = 1.0, lang: str | None = None) -> np.ndarray:
        """Return mono float32 samples at `sample_rate`, without leading or trailing silence."""

    def default_lang(self, voice: str) -> str | None:
        """Language to phonemize with when neither the speaker nor the episode sets one."""
        return None
