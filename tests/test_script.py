import pytest

from podcast_tts import PodcastError, parse
from podcast_tts.script import Chapter, Line, Pause

HEADER = """---
title: Test
speakers:
  ALEX: {voice: af_heart}
  SAM: am_michael
---
"""


def test_turns_continuations_paragraphs_pauses_and_chapters():
    ep = parse(
        HEADER
        + """# Intro
ALEX: Hello
and welcome.

Second paragraph.
<!-- a comment
spanning lines -->
sam: Note: this colon is not a speaker.
[pause 1.5]
SAM: Bye.
"""
    )
    assert ep.events == [
        Chapter("Intro"),
        Line("ALEX", "Hello and welcome.", 8),
        Line("ALEX", "Second paragraph.", 11),
        Line("SAM", "Note: this colon is not a speaker.", 14),
        Pause(1.5),
        Line("SAM", "Bye.", 16),
    ]
    assert ep.speakers["SAM"].voice == "am_michael"


def test_text_without_speaker_reports_line_number():
    with pytest.raises(PodcastError, match=r":7: text without a speaker"):
        parse(HEADER + "Nobody says this.\n")


def test_heading_resets_current_speaker():
    with pytest.raises(PodcastError, match="text without a speaker"):
        parse(HEADER + "ALEX: hi\n# Part two\norphan line\n")


def test_unknown_front_matter_key_is_rejected():
    with pytest.raises(PodcastError, match="unknown front-matter key"):
        parse(HEADER.replace("title: Test", "titel: Test") + "ALEX: hi\n")


def test_speed_out_of_range_is_rejected():
    with pytest.raises(PodcastError, match="speed must be between"):
        parse(HEADER.replace("{voice: af_heart}", "{voice: af_heart, speed: 3}") + "ALEX: hi\n")


def test_default_speakers_when_omitted():
    ep = parse("---\ntitle: T\n---\nALEX: hi\nSAM: hello\n")
    assert {n: s.voice for n, s in ep.speakers.items()} == {"ALEX": "af_heart", "SAM": "af_aoede"}


def test_default_speakers_only_for_kokoro():
    with pytest.raises(PodcastError, match="needs a 'speakers' mapping"):
        parse("---\ntitle: T\nengine: say\n---\nALEX: hi\n")


def test_custom_pauses_and_output_path(tmp_path):
    src = tmp_path / "ep.md"
    ep = parse(HEADER.replace("title: Test", "title: T\npauses: {turn: 0.8}\noutput: out/ep.m4a") + "ALEX: hi\n", source=src)
    assert ep.pauses.turn == 0.8
    assert ep.pauses.paragraph == 0.3
    assert ep.output == tmp_path / "out" / "ep.m4a"
