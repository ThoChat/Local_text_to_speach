"""Content-addressed cache of synthesized lines, so editing one line re-renders only that line."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import soundfile as sf

from . import paths


class SegmentCache:
    def __init__(self, root: Path | None = None):
        self.root = root or paths.cache_dir()

    @staticmethod
    def key(**fields: object) -> str:
        blob = json.dumps(fields, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()

    def get(self, key: str, sample_rate: int) -> np.ndarray | None:
        path = self._path(key)
        if not path.is_file():
            return None
        audio, sr = sf.read(path, dtype="float32")
        return audio if sr == sample_rate else None

    def put(self, key: str, audio: np.ndarray, sample_rate: int) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(path.name + ".part")
        sf.write(part, audio, sample_rate, subtype="FLOAT", format="WAV")
        part.replace(path)  # atomic: an interrupted render never leaves a truncated entry

    def _path(self, key: str) -> Path:
        return self.root / key[:2] / f"{key}.wav"
