"""script -> validated episode -> synthesized lines (cached) -> timeline -> audio file."""

from __future__ import annotations

import difflib
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import mixer, text
from .cache import SegmentCache
from .engines import Engine
from .errors import PodcastError
from .script import Chapter, Episode, Line, Pause, Speaker

WORDS_PER_MINUTE = 160  # rough speaking rate at speed 1.0, for duration estimates

Log = Callable[[str], None]


def _stderr(message: str) -> None:
    print(message, file=sys.stderr)


@dataclass
class Report:
    lines: int = 0
    words: int = 0
    synthesized: int = 0
    cached: int = 0
    duration: float = 0.0
    chapters: list[mixer.ChapterMark] = field(default_factory=list)
    output: Path | None = None
    warnings: list[str] = field(default_factory=list)


def validate(episode: Episode, engine: Engine, lexicon: dict[str, str] | None = None) -> Report:
    """Catch every problem that would otherwise surface halfway through a long render."""
    known = set(engine.voices())
    for speaker in episode.speakers.values():
        if speaker.voice not in known:
            close = difflib.get_close_matches(speaker.voice, known, n=3)
            hint = f" (did you mean: {', '.join(close)}?)" if close else f" (see: uv run podcast voices --engine {engine.name})"
            raise PodcastError(f"speaker {speaker.name}: voice {speaker.voice!r} not available in {engine.name}{hint}")

    report = Report()
    used = set()
    speak = _speakable(episode, lexicon)
    for line in episode.lines:
        spoken = speak(line.text)
        if not any(ch.isalnum() for ch in spoken):
            raise PodcastError(f"{episode.source or '<script>'}:{line.lineno}: nothing to say in {line.text!r}")
        used.add(line.speaker)
        report.lines += 1
        report.words += len(spoken.split())
    for name in episode.speakers:
        if name not in used:
            report.warnings.append(f"speaker {name} is declared but never speaks")
    if any(isinstance(e, Chapter) for e in episode.events[-1:]):
        report.warnings.append("the script ends with a heading; that chapter is empty and will be dropped")
    return report


def build_timeline(
    episode: Episode,
    engine: Engine,
    *,
    lexicon: dict[str, str] | None = None,
    cache: SegmentCache | None = None,
    fresh: bool = False,
    log: Log = _stderr,
) -> tuple[mixer.Timeline, Report]:
    report = validate(episode, engine, lexicon)
    speak = _speakable(episode, lexicon)
    p = episode.pauses
    timeline = mixer.Timeline(engine.sample_rate)
    timeline.silence(p.lead_in)

    previous: str | None = None  # speaker of the last line placed
    explicit: float | None = None  # seconds of [pause] since that line
    chapter: str | None = None  # heading waiting for its first line
    n = 0
    for event in episode.events:
        if isinstance(event, Pause):
            explicit = (explicit or 0.0) + event.seconds
            continue
        if isinstance(event, Chapter):
            chapter = event.title
            continue
        assert isinstance(event, Line)

        n += 1
        speaker = episode.speakers[event.speaker]
        spoken = speak(event.text)
        audio, hit = _synthesize(engine, cache, spoken, speaker, episode.lang, fresh)
        report.cached += hit
        report.synthesized += not hit
        log(f"[{n}/{report.lines}] {'cached' if hit else 'voiced'}  {speaker.name}: {_preview(spoken)}")

        if previous is None:
            gap = explicit or 0.0
        elif explicit is not None:
            gap = explicit
        elif chapter is not None:
            gap = p.chapter
        else:
            gap = p.turn if speaker.name != previous else p.paragraph
        timeline.silence(gap)
        if chapter is not None:
            timeline.chapter(chapter)
        timeline.speech(audio)
        previous, explicit, chapter = speaker.name, None, None

    timeline.silence((explicit or 0.0) + p.tail)
    report.duration = timeline.duration
    report.chapters = list(timeline.chapters)
    return timeline, report


def render(
    episode: Episode,
    engine: Engine,
    output: Path,
    *,
    lexicon: dict[str, str] | None = None,
    cache: SegmentCache | None = None,
    fresh: bool = False,
    loudness: float | None = -16.0,
    log: Log = _stderr,
) -> Report:
    timeline, report = build_timeline(episode, engine, lexicon=lexicon, cache=cache, fresh=fresh, log=log)
    log(f"mixing {report.duration / 60:.1f} min -> {output}")
    mixer.export(
        timeline.render(), timeline.sample_rate, output,
        title=episode.title, chapters=timeline.chapters, loudness=loudness,
    )  # fmt: skip
    report.output = output
    return report


def _speakable(episode: Episode, lexicon: dict[str, str] | None) -> Callable[[str], str]:
    # Episode entries override the global lexicon
    replace = text.compile_lexicon({**(lexicon or {}), **episode.lexicon})
    return lambda raw: replace(text.clean(raw))


def _synthesize(
    engine: Engine,
    cache: SegmentCache | None,
    spoken: str,
    speaker: Speaker,
    episode_lang: str | None,
    fresh: bool,
) -> tuple[np.ndarray, bool]:
    lang = speaker.lang or episode_lang or engine.default_lang(speaker.voice)
    key = SegmentCache.key(engine=engine.identity, voice=speaker.voice, speed=speaker.speed, lang=lang, text=spoken)
    if cache is not None and not fresh:
        audio = cache.get(key, engine.sample_rate)
        if audio is not None:
            return audio, True
    audio = engine.synthesize(spoken, speaker.voice, speaker.speed, lang)
    if cache is not None:
        cache.put(key, audio, engine.sample_rate)
    return audio, False


def _preview(spoken: str, width: int = 70) -> str:
    return spoken if len(spoken) <= width else spoken[: width - 1] + "…"
