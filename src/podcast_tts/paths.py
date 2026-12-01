"""Where the tool keeps model files, the segment cache and the global lexicon."""

from __future__ import annotations

import os
from pathlib import Path


def data_home() -> Path:
    """Root for models/, .cache/ and lexicon.yaml.

    $PODCAST_TTS_HOME wins; otherwise the project folder when running from a
    checkout (editable install), otherwise ~/.cache/podcast-tts.
    """
    env = os.environ.get("PODCAST_TTS_HOME")
    if env:
        return Path(env).expanduser()
    project = Path(__file__).resolve().parents[2]
    if (project / "pyproject.toml").is_file():
        return project
    return Path.home() / ".cache" / "podcast-tts"


def models_dir() -> Path:
    return data_home() / "models"


def cache_dir() -> Path:
    return data_home() / ".cache" / "segments"


def default_lexicon() -> Path:
    return data_home() / "lexicon.yaml"
