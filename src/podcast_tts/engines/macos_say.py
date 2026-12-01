"""macOS `say`: no download, robotic but instant. Handy for drafting a script's pacing."""

from __future__ import annotations

import platform
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

from ..errors import PodcastError
from .base import Engine

_VOICE_LINE = re.compile(r"^(.*?)\s+([a-z]{2,3}_[A-Za-z0-9]+)\s+#")


class SayEngine(Engine):
    name = "say"
    sample_rate = 24_000
    words_per_minute = 180  # at speed 1.0

    def __init__(self, variant: str | None = None):
        if shutil.which("say") is None:
            raise PodcastError("the 'say' engine needs macOS")
        if variant:
            raise PodcastError("the 'say' engine has no model variants")
        self._voices: list[str] | None = None

    @property
    def identity(self) -> str:
        return f"say|macOS {platform.mac_ver()[0]}"

    def voices(self) -> list[str]:
        if self._voices is None:
            out = subprocess.run(["say", "-v", "?"], capture_output=True, text=True, check=True).stdout
            self._voices = sorted(m.group(1).strip() for line in out.splitlines() if (m := _VOICE_LINE.match(line)))
        return self._voices

    def synthesize(self, text: str, voice: str, speed: float = 1.0, lang: str | None = None) -> np.ndarray:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "say.wav"
            cmd = [
                "say", "-v", voice, "-r", str(round(self.words_per_minute * speed)),
                "--file-format=WAVE", f"--data-format=LEF32@{self.sample_rate}", "-o", str(out),
            ]  # fmt: skip
            # Text goes through stdin so a line starting with '-' is never read as an option
            result = subprocess.run(cmd, input=text, capture_output=True, text=True)
            if result.returncode != 0:
                raise PodcastError(f"say failed: {result.stderr.strip()}")
            audio, sample_rate = sf.read(out, dtype="float32")
        if audio.ndim > 1:
            audio = audio.mean(axis=1)
        if sample_rate != self.sample_rate:
            raise RuntimeError(f"say returned {sample_rate} Hz audio, expected {self.sample_rate} Hz")
        return _trim(audio)


def _trim(audio: np.ndarray, threshold: float = 1e-3) -> np.ndarray:
    loud = np.flatnonzero(np.abs(audio) > threshold)
    return audio[loud[0] : loud[-1] + 1] if loud.size else audio[:0]
