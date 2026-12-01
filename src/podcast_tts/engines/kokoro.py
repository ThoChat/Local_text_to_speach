"""Kokoro-82M through kokoro-onnx: local neural TTS, 24 kHz, ~50 voices in one model."""

from __future__ import annotations

from importlib.metadata import version
from pathlib import Path

import numpy as np

from .. import models
from ..errors import PodcastError
from .base import Engine

# The first letter of a Kokoro voice name is its language (af_heart = American female)
LANG_BY_PREFIX = {
    "a": "en-us",
    "b": "en-gb",
    "e": "es",
    "f": "fr-fr",
    "h": "hi",
    "i": "it",
    "j": "ja",
    "p": "pt-br",
    "z": "cmn",
}


class KokoroEngine(Engine):
    name = "kokoro"
    sample_rate = 24_000

    def __init__(self, variant: str | None = None, model_dir: Path | None = None):
        self.variant = variant or models.DEFAULT_VARIANT
        self.model_path, self.voices_path = models.kokoro_paths(self.variant, model_dir)
        self._tts = None
        self._voices: list[str] | None = None

    @property
    def identity(self) -> str:
        return f"kokoro-onnx {version('kokoro-onnx')}|{self.model_path.name}|{self.voices_path.name}"

    def voices(self) -> list[str]:
        if self._voices is None:
            self._require_files()
            # The voices file is an .npz archive; reading its index avoids loading the model
            with np.load(self.voices_path) as npz:
                self._voices = sorted(npz.files)
        return self._voices

    def default_lang(self, voice: str) -> str | None:
        return LANG_BY_PREFIX.get(voice[:1])

    def synthesize(self, text: str, voice: str, speed: float = 1.0, lang: str | None = None) -> np.ndarray:
        tts = self._load()
        audio, sample_rate = tts.create(
            text, voice=voice, speed=speed, lang=lang or self.default_lang(voice) or "en-us"
        )
        if sample_rate != self.sample_rate:
            raise RuntimeError(f"Kokoro returned {sample_rate} Hz audio, expected {self.sample_rate} Hz")
        return np.asarray(audio, dtype=np.float32)

    def _load(self):
        if self._tts is None:
            self._require_files()
            from kokoro_onnx import Kokoro  # heavy import (onnxruntime), only when synthesizing

            self._tts = Kokoro(str(self.model_path), str(self.voices_path))
        return self._tts

    def _require_files(self) -> None:
        missing = [p for p in (self.model_path, self.voices_path) if not p.is_file()]
        if missing:
            flag = "" if self.variant == models.DEFAULT_VARIANT else f" --variant {self.variant}"
            raise PodcastError(
                "Kokoro model files missing: "
                + ", ".join(str(p) for p in missing)
                + f"\nrun: uv run podcast download{flag}"
            )
