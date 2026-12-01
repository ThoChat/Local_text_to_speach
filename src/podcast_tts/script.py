"""Episode scripts: Markdown with YAML front matter and `SPEAKER: text` turns.

    ---
    title: My episode
    speakers:                   <- optional for Kokoro; default ALEX af_heart, SAM af_aoede
      ALEX: {voice: af_heart}
      SAM:  {voice: am_michael, speed: 1.05}
    ---
    # Intro                     <- chapter marker (not spoken)
    ALEX: Welcome back.         <- a turn
    Lines without a prefix continue the current turn.

    A blank line starts a new paragraph of the same speaker.
    [pause 1.5]                 <- explicit silence, in seconds
    <!-- comments are ignored -->
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, fields
from pathlib import Path

import yaml

from .errors import PodcastError


@dataclass(frozen=True)
class Speaker:
    name: str
    voice: str
    speed: float = 1.0
    lang: str | None = None


@dataclass(frozen=True)
class Line:
    speaker: str
    text: str
    lineno: int


@dataclass(frozen=True)
class Pause:
    seconds: float


@dataclass(frozen=True)
class Chapter:
    title: str


Event = Line | Pause | Chapter


@dataclass(frozen=True)
class Pauses:
    """Automatic silences, in seconds. An explicit [pause] replaces the automatic gap."""

    turn: float = 0.45  # between two different speakers
    paragraph: float = 0.3  # between two paragraphs of the same speaker
    chapter: float = 1.2  # before the first line of a new chapter
    lead_in: float = 0.3  # start of the episode
    tail: float = 1.0  # end of the episode


@dataclass
class Episode:
    title: str
    engine: str
    speakers: dict[str, Speaker]
    events: list[Event]
    source: Path | None = None
    variant: str | None = None
    lang: str | None = None
    pauses: Pauses = field(default_factory=Pauses)
    lexicon: dict[str, str] = field(default_factory=dict)
    output: Path | None = None

    @property
    def lines(self) -> list[Line]:
        return [e for e in self.events if isinstance(e, Line)]


_FRONT = re.compile(r"\A---[ \t]*\n(.*?)\n---[ \t]*(?:\n|\Z)", re.S)
_COMMENT = re.compile(r"<!--.*?-->", re.S)
_PAUSE = re.compile(r"^\[\s*pause\s+(\d+(?:\.\d+)?)\s*s?\s*\]$", re.I)
_HEADING = re.compile(r"^#{1,6}\s+(.+?)\s*#*$")
_SPEAKER_NAME = re.compile(r"[A-Za-z][\w\-]*")
_KEYS = {"title", "engine", "variant", "lang", "speakers", "pauses", "lexicon", "output"}
_SPEAKER_KEYS = {"voice", "speed", "lang"}
# Hosts used when a Kokoro script has no `speakers` key
DEFAULT_SPEAKERS = {"ALEX": "af_heart", "SAM": "af_aoede"}


def load(path: str | Path) -> Episode:
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        raise PodcastError(f"cannot read {path}: {e.strerror}") from e
    return parse(text, source=path)


def parse(text: str, source: Path | None = None) -> Episode:
    where = str(source) if source else "<script>"
    m = _FRONT.match(text)
    if not m:
        raise PodcastError(f"{where}: missing YAML front matter (a block between two '---' lines at the top)")
    try:
        meta = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError as e:
        raise PodcastError(f"{where}: invalid front matter: {e}") from e
    if not isinstance(meta, dict):
        raise PodcastError(f"{where}: front matter must be a mapping of keys to values")
    unknown = set(meta) - _KEYS
    if unknown:
        raise PodcastError(
            f"{where}: unknown front-matter key(s): {', '.join(sorted(unknown))} "
            f"(allowed: {', '.join(sorted(_KEYS))})"
        )

    engine = str(meta.get("engine", "kokoro"))
    raw_speakers = meta.get("speakers")
    if raw_speakers is None and engine == "kokoro":
        raw_speakers = dict(DEFAULT_SPEAKERS)
    speakers = _parse_speakers(raw_speakers, where)
    pauses = _parse_pauses(meta.get("pauses") or {}, where)
    lexicon = _parse_lexicon(meta.get("lexicon") or {}, where)

    first_body_line = text[: m.end()].count("\n") + 1
    # Blank out comments but keep their newlines so error line numbers stay right
    body = _COMMENT.sub(lambda c: "\n" * c.group(0).count("\n"), text[m.end() :])
    events = _parse_body(body, speakers, first_body_line, where)
    if not any(isinstance(e, Line) for e in events):
        raise PodcastError(f"{where}: no speaker lines found")

    output = meta.get("output")
    if output is not None:
        output = Path(str(output)).expanduser()
        if source is not None and not output.is_absolute():
            output = source.parent / output
    elif source is not None:
        output = source.with_suffix(".mp3")

    return Episode(
        title=str(meta.get("title") or (source.stem if source else "Untitled")),
        engine=engine,
        speakers=speakers,
        events=events,
        source=source,
        variant=None if meta.get("variant") is None else str(meta["variant"]),
        lang=None if meta.get("lang") is None else str(meta["lang"]),
        pauses=pauses,
        lexicon=lexicon,
        output=output,
    )


def _parse_speakers(raw: object, where: str) -> dict[str, Speaker]:
    if not isinstance(raw, dict) or not raw:
        raise PodcastError(
            f"{where}: front matter needs a 'speakers' mapping, e.g.\n"
            "  speakers:\n    ALEX: {voice: af_heart}\n    SAM: {voice: af_aoede}"
        )
    speakers: dict[str, Speaker] = {}
    for name, cfg in raw.items():
        name = str(name)
        if not _SPEAKER_NAME.fullmatch(name):
            raise PodcastError(f"{where}: speaker name {name!r} must be one word (letters, digits, _ or -)")
        if isinstance(cfg, str):
            cfg = {"voice": cfg}
        if not isinstance(cfg, dict) or "voice" not in cfg:
            raise PodcastError(f"{where}: speaker {name} needs a voice, e.g. {name}: {{voice: af_heart}}")
        extra = set(cfg) - _SPEAKER_KEYS
        if extra:
            raise PodcastError(f"{where}: speaker {name} has unknown key(s): {', '.join(sorted(extra))}")
        try:
            speed = float(cfg.get("speed", 1.0))
        except (TypeError, ValueError):
            raise PodcastError(f"{where}: speaker {name}: speed must be a number") from None
        if not 0.5 <= speed <= 2.0:
            raise PodcastError(f"{where}: speaker {name}: speed must be between 0.5 and 2.0, got {speed}")
        lang = cfg.get("lang")
        speakers[name] = Speaker(name, str(cfg["voice"]), speed, None if lang is None else str(lang))
    return speakers


def _parse_pauses(raw: object, where: str) -> Pauses:
    if not isinstance(raw, dict):
        raise PodcastError(f"{where}: 'pauses' must be a mapping")
    allowed = {f.name for f in fields(Pauses)}
    unknown = set(raw) - allowed
    if unknown:
        raise PodcastError(f"{where}: unknown pause key(s): {', '.join(sorted(unknown))} (allowed: {', '.join(sorted(allowed))})")
    values = {}
    for key, value in raw.items():
        try:
            values[key] = float(value)
        except (TypeError, ValueError):
            raise PodcastError(f"{where}: pauses.{key} must be a number of seconds") from None
        if values[key] < 0:
            raise PodcastError(f"{where}: pauses.{key} cannot be negative")
    return Pauses(**values)


def _parse_lexicon(raw: object, where: str) -> dict[str, str]:
    if not isinstance(raw, dict):
        raise PodcastError(f"{where}: 'lexicon' must be a mapping of word -> how to say it")
    return {str(k): str(v) for k, v in raw.items()}


def _parse_body(body: str, speakers: dict[str, Speaker], first_lineno: int, where: str) -> list[Event]:
    canonical = {name.lower(): name for name in speakers}
    names = "|".join(re.escape(n) for n in sorted(speakers, key=len, reverse=True))
    turn = re.compile(rf"^({names})\s*:\s*(.*)$", re.I)

    events: list[Event] = []
    current: str | None = None  # speaker of the turn in progress
    buf: list[str] = []
    buf_line = 0

    def flush() -> None:
        if buf:
            events.append(Line(current, " ".join(buf), buf_line))
            buf.clear()

    for offset, raw in enumerate(body.splitlines()):
        lineno = first_lineno + offset
        line = raw.strip()
        if not line:
            flush()
            continue
        if m := _PAUSE.match(line):
            flush()
            events.append(Pause(float(m.group(1))))
            continue
        if m := _HEADING.match(line):
            flush()
            events.append(Chapter(m.group(1)))
            current = None  # a new chapter must name its speaker
            continue
        if m := turn.match(line):
            flush()
            current = canonical[m.group(1).lower()]
            if rest := m.group(2).strip():
                buf.append(rest)
                buf_line = lineno
            continue
        if current is None:
            raise PodcastError(
                f"{where}:{lineno}: text without a speaker; start the line with one of: "
                + ", ".join(f"{n}:" for n in speakers)
            )
        if not buf:
            buf_line = lineno
        buf.append(line)
    flush()
    return events
