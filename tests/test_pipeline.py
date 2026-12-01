import shutil

import numpy as np
import pytest
import soundfile as sf

from podcast_tts import PodcastError, parse, pipeline
from podcast_tts.cache import SegmentCache
from podcast_tts.engines import Engine

SR = 1000


class FakeEngine(Engine):
    """One second of tone per line; records what it was asked to say."""

    name = "fake"
    sample_rate = SR

    def __init__(self):
        self.calls = []

    @property
    def identity(self):
        return "fake-1"

    def voices(self):
        return ["v1", "v2"]

    def synthesize(self, text, voice, speed=1.0, lang=None):
        self.calls.append((text, voice, lang))
        return np.full(SR, 0.5, dtype=np.float32)


SCRIPT = """---
title: T
speakers:
  A: {voice: v1}
  B: {voice: v2, lang: en-gb}
pauses: {turn: 0.5, paragraph: 0.25, chapter: 2, lead_in: 0.1, tail: 0.4}
lexicon: {cm: centimetres}
---
# One
A: first 60 cm

A: same speaker
B: other speaker
[pause 3]
B: after explicit pause
# Two
A: new chapter
"""


def quiet(_):
    pass


def test_gaps_chapters_and_lexicon():
    engine = FakeEngine()
    timeline, report = pipeline.build_timeline(parse(SCRIPT), engine, log=quiet)
    # lead_in + 5 lines + paragraph + turn + explicit + chapter + tail
    assert report.duration == pytest.approx(0.1 + 5 + 0.25 + 0.5 + 3 + 2 + 0.4)
    assert [(c.title, round(c.start, 3)) for c in report.chapters] == [("One", 0.1), ("Two", 0.1 + 4 + 0.25 + 0.5 + 3 + 2)]
    assert engine.calls[0] == ("first 60 centimetres", "v1", None)
    assert engine.calls[2][2] == "en-gb"


def test_cache_reuses_unchanged_lines(tmp_path):
    cache = SegmentCache(tmp_path)
    _, first = pipeline.build_timeline(parse(SCRIPT), FakeEngine(), cache=cache, log=quiet)
    edited = SCRIPT.replace("same speaker", "same speaker, edited")
    engine = FakeEngine()
    _, second = pipeline.build_timeline(parse(edited), engine, cache=cache, log=quiet)
    assert (first.synthesized, second.synthesized, second.cached) == (5, 1, 4)
    assert engine.calls == [("same speaker, edited", "v1", None)]


def test_unknown_voice_suggests_close_match():
    with pytest.raises(PodcastError, match="did you mean: v1"):
        pipeline.validate(parse(SCRIPT.replace("voice: v1", "voice: v11")), FakeEngine())


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
def test_render_writes_audio_file(tmp_path):
    out = tmp_path / "ep.flac"
    pipeline.render(parse(SCRIPT), FakeEngine(), out, loudness=None, log=quiet)
    audio, sr = sf.read(out)
    assert sr == 44100
    assert len(audio) / sr == pytest.approx(11.25, abs=0.01)
