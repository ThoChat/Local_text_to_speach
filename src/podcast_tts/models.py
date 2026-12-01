"""Locate and download the Kokoro model files."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from . import paths
from .errors import PodcastError

RELEASE_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1"
KOKORO_VARIANTS = {
    "fp32": "kokoro-v1.0.onnx",  # 325 MB, reference quality
    "fp16": "kokoro-v1.0.fp16.onnx",  # 164 MB
    "int8": "kokoro-v1.0.int8.onnx",  # 114 MB, smallest, slightly lower quality
}
KOKORO_VOICES = "voices-v1.0.bin"  # 28 MB, shared by all variants
DEFAULT_VARIANT = "fp32"


def kokoro_paths(variant: str, model_dir: Path | None = None) -> tuple[Path, Path]:
    if variant not in KOKORO_VARIANTS:
        raise PodcastError(f"unknown Kokoro variant {variant!r} (choose from: {', '.join(KOKORO_VARIANTS)})")
    root = model_dir or paths.models_dir()
    return root / KOKORO_VARIANTS[variant], root / KOKORO_VOICES


def download_kokoro(variant: str = DEFAULT_VARIANT, model_dir: Path | None = None) -> list[Path]:
    """Fetch the missing files for `variant`; return the paths that were downloaded."""
    if shutil.which("curl") is None:
        raise PodcastError("downloading needs curl; fetch the files by hand from " + RELEASE_URL)
    fetched = []
    for path in kokoro_paths(variant, model_dir):
        if path.is_file():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        part = path.with_name(path.name + ".part")
        url = f"{RELEASE_URL}/{path.name}"
        print(f"downloading {url}")
        # HTTP/1.1: GitHub's CDN tends to reset long HTTP/2 transfers (curl exit 92).
        # -C - resumes from the .part file, both on retry and on a later re-run.
        cmd = ["curl", "-L", "--fail", "--http1.1", "--retry", "5", "--retry-delay", "2", "--retry-all-errors"]
        cmd += ["-C", "-", "--progress-bar", "-o", str(part), url]
        result = subprocess.run(cmd)
        if result.returncode != 0:
            raise PodcastError(
                f"download of {path.name} failed (curl exit code {result.returncode}); "
                "run the command again to resume"
            )
        part.replace(path)
        fetched.append(path)
    return fetched
