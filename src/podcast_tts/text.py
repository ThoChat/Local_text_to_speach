"""Turn a script line into the text the engine should read aloud."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from pathlib import Path

import yaml

from .errors import PodcastError

_LINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")
_CODE = re.compile(r"`([^`]*)`")
_EMPHASIS = re.compile(r"\*{1,2}([^*]+)\*{1,2}")


def clean(text: str) -> str:
    """Drop Markdown that should not be read aloud: links keep their label, emphasis and code marks go."""
    text = _LINK.sub(r"\1", text)
    text = _CODE.sub(r"\1", text)
    text = _EMPHASIS.sub(r"\1", text)
    return " ".join(text.split())


def compile_lexicon(lexicon: Mapping[str, str]) -> Callable[[str], str]:
    """Whole-word, case-sensitive replacement; longer entries win over their prefixes."""
    if not lexicon:
        return lambda text: text
    keys = sorted(lexicon, key=len, reverse=True)
    pattern = re.compile("|".join(rf"(?<!\w){re.escape(k)}(?!\w)" for k in keys))
    return lambda text: pattern.sub(lambda m: lexicon[m.group(0)], text)


def load_lexicon(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        raise PodcastError(f"{path}: invalid YAML: {e}") from e
    if not isinstance(data, dict):
        raise PodcastError(f"{path}: the lexicon must be a mapping of word -> how to say it")
    return {str(k): str(v) for k, v in data.items()}
