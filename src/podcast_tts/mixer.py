"""Assemble speech clips and silences on a timeline, then export with ffmpeg."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile as sf

from .errors import PodcastError

FADE_SECONDS = 0.005  # removes clicks where a clip starts or stops mid-waveform

_CODECS = {
    ".mp3": ["-c:a", "libmp3lame", "-q:a", "2", "-id3v2_version", "3"],
    ".m4a": ["-c:a", "aac", "-b:a", "128k"],
    ".flac": ["-c:a", "flac"],
    ".wav": ["-c:a", "pcm_s16le"],
}
_CHAPTER_FORMATS = {".mp3", ".m4a"}


@dataclass(frozen=True)
class ChapterMark:
    title: str
    start: float  # seconds


class Timeline:
    def __init__(self, sample_rate: int):
        self.sample_rate = sample_rate
        self.chapters: list[ChapterMark] = []
        self._parts: list[np.ndarray] = []
        self._samples = 0

    @property
    def duration(self) -> float:
        return self._samples / self.sample_rate

    def silence(self, seconds: float) -> None:
        self._append(np.zeros(round(seconds * self.sample_rate), dtype=np.float32))

    def speech(self, audio: np.ndarray) -> None:
        audio = np.array(audio, dtype=np.float32)  # copy: the cached clip must stay untouched
        n = min(round(FADE_SECONDS * self.sample_rate), len(audio) // 2)
        if n:
            ramp = np.linspace(0.0, 1.0, n, dtype=np.float32)
            audio[:n] *= ramp
            audio[-n:] *= ramp[::-1]
        self._append(audio)

    def chapter(self, title: str) -> None:
        self.chapters.append(ChapterMark(title, self.duration))

    def render(self) -> np.ndarray:
        return np.concatenate(self._parts) if self._parts else np.zeros(0, dtype=np.float32)

    def _append(self, audio: np.ndarray) -> None:
        if len(audio):
            self._parts.append(audio)
            self._samples += len(audio)


def export(
    audio: np.ndarray,
    sample_rate: int,
    output: Path,
    *,
    title: str,
    chapters: list[ChapterMark] = (),
    loudness: float | None = -16.0,
) -> None:
    """Write `output` (.mp3, .m4a, .flac or .wav); normalize to `loudness` LUFS (-16 is the podcast norm)."""
    suffix = output.suffix.lower()
    if suffix not in _CODECS:
        raise PodcastError(f"unsupported output format {output.suffix!r} (use {', '.join(_CODECS)})")
    if shutil.which("ffmpeg") is None:
        raise PodcastError("ffmpeg not found; install it with: brew install ffmpeg")
    output.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        mix = Path(tmp) / "mix.wav"
        sf.write(mix, audio, sample_rate, subtype="FLOAT")
        meta = Path(tmp) / "meta.txt"
        meta.write_text(_ffmetadata(title, chapters, len(audio) / sample_rate), encoding="utf-8")

        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(mix), "-i", str(meta)]
        cmd += ["-map", "0:a", "-map_metadata", "1"]
        cmd += ["-map_chapters", "1" if suffix in _CHAPTER_FORMATS else "-1"]
        if loudness is not None:
            cmd += ["-af", f"loudnorm=I={loudness}:TP=-1.5:LRA=11"]
        cmd += ["-ar", "44100", "-ac", "1", *_CODECS[suffix], str(output)]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise PodcastError(f"ffmpeg failed:\n{result.stderr.strip()}")


def _ffmetadata(title: str, chapters: list[ChapterMark], total: float) -> str:
    lines = [";FFMETADATA1", f"title={_escape(title)}"]
    for i, chapter in enumerate(chapters):
        end = chapters[i + 1].start if i + 1 < len(chapters) else total
        lines += [
            "[CHAPTER]",
            "TIMEBASE=1/1000",
            f"START={round(chapter.start * 1000)}",
            f"END={round(end * 1000)}",
            f"title={_escape(chapter.title)}",
        ]
    return "\n".join(lines) + "\n"


def _escape(value: str) -> str:
    for ch in "\\=;#\n":
        value = value.replace(ch, "\\" + ch)
    return value
