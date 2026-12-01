# podcast-tts

Turn a two-voice script into a podcast-style MP3, fully offline, with the
[Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) neural TTS model
(via [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx)).

```sh
uv sync                                   # Python 3.13 env with dependencies
uv run podcast download                   # Kokoro model + voices into models/ (~350 MB)
uv run podcast check episodes/example.md  # validate, estimate length
uv run podcast render episodes/example.md --play
```

Needs `ffmpeg` on the PATH (`brew install ffmpeg`).

## Writing a script

An episode is a Markdown file with YAML front matter:

```markdown
---
title: Bottleneck flow in two minutes
speakers:
  ALEX: {voice: af_heart}              # American female
  SAM:  {voice: bm_george, speed: 1.05} # British male; lang en-gb is inferred
lexicon:                                # this episode only
  JuPedSim: you ped sim
pauses: {turn: 0.45, paragraph: 0.3, chapter: 1.2}   # optional, seconds
output: bottleneck.m4a                  # optional, default <script>.mp3
---

# Intro                         ← chapter marker, written into the MP3/M4A
ALEX: Welcome back.             ← a turn
Lines without a prefix continue the turn.

A blank line starts a new paragraph of the same speaker.
[pause 1.5]                     ← explicit silence, replaces the automatic gap
<!-- comments are not spoken -->
SAM: ...
```

`speakers` is optional with the Kokoro engine. Without it, the hosts are ALEX
(`af_heart`) and SAM (`af_aoede`), both American female.

Other front-matter keys: `engine` (`kokoro`, default, or `say`), `variant`
(`fp32`, `fp16`, `int8`), `lang` (default phonemizer language for all speakers).
Unknown keys are rejected, so typos fail fast.

## Commands

| Command | Purpose |
|---|---|
| `podcast check SCRIPT` | Parse, check voices and pronunciations, estimate duration. No synthesis. |
| `podcast render SCRIPT [-o out.m4a] [--fresh] [--play]` | Render. Unchanged lines come from the cache. |
| `podcast preview "text" -v VOICE` | Audition a voice or a lexicon fix. |
| `podcast voices [--engine say]` | List voices. |
| `podcast download [--variant int8]` | Fetch model files. |

## Voices

Kokoro has 54 voices, all stored in `models/voices-v1.0.bin`, which `podcast download`
fetches together with the model. The first letter of a voice name is the language
(`a` American English, `b` British English, ...), the second is `f` female or `m` male.
The voice also sets the phonemizer language, so a `b*` voice gets British pronunciation.

| Accent | Female | Male |
|---|---|---|
| American English | `af_` alloy, aoede, bella, heart, jessica, kore, nicole, nova, river, sarah, sky | `am_` adam, echo, eric, fenrir, liam, michael, onyx, puck, santa |
| British English | `bf_` alice, emma, isabella, lily | `bm_` daniel, fable, george, lewis |

Other languages: Spanish `e*`, French `ff_siwis` (only one), Hindi `h*`, Italian `i*`,
Japanese `j*`, Brazilian Portuguese `p*`, Mandarin `z*`. There is no German voice.

Quality varies a lot. The best-rated English voices are `af_heart`, `af_bella`, `bf_emma`,
`am_michael`, `am_fenrir` and `bm_george`. Grades for every voice are in
[VOICES.md](https://huggingface.co/hexgrad/Kokoro-82M/blob/main/VOICES.md) (names and grades only, no audio).
For two hosts, an American and a British voice are easier to tell apart than two of the same accent.

### Testing voices

**In the browser, without installing anything:** the official demo,
[hexgrad/Kokoro-TTS](https://huggingface.co/spaces/hexgrad/Kokoro-TTS) on Hugging Face.
It may queue you when busy. Sites such as kokorottsai.com and kokorotts.net are not
affiliated with the model author.

**Locally, with your own text** (plays right away; `-o` saves a file instead):

```sh
uv run podcast voices                                          # list available voices
uv run podcast preview "Welcome back to the show." -v bf_emma
uv run podcast preview "Welcome back to the show." -v bf_emma --speed 1.1
uv run podcast preview "Welcome back to the show." -v am_michael -o michael.wav
```

Test with a sentence from your episode, ideally one with the technical terms
it contains. The same command checks lexicon fixes.

The `say` engine uses the macOS system voices (`podcast voices --engine say`,
`podcast preview "..." --engine say -v Daniel`). They render instantly but sound
much worse, so use them only for drafts.

## Architecture

```
episodes/foo.md
     │
     ▼
 script.py ──► Episode(speakers, events = [Chapter | Line | Pause], pauses, lexicon)
     │
     ▼
 pipeline.validate ── voices exist? any line empty after text prep? (fails before any audio work)
     │
     ▼
 pipeline.build_timeline ── for each Line:
     │      text.py      clean Markdown, apply lexicon (global lexicon.yaml < episode lexicon)
     │      cache.py     key = sha256(engine identity, voice, speed, lang, text)
     │                   hit  → load WAV          miss → engines/*.synthesize → store WAV
     │      mixer.Timeline  insert gap (turn / paragraph / chapter / explicit [pause]),
     │                      mark chapter, append clip with 5 ms fades
     ▼
 mixer.export ── float WAV ─► ffmpeg: loudnorm (−16 LUFS), 44.1 kHz mono,
                              MP3/M4A + title and chapter metadata
```

| Module | Responsibility |
|---|---|
| [script.py](src/podcast_tts/script.py) | Parse and validate the script format. Pure, no audio. |
| [text.py](src/podcast_tts/text.py) | What the engine actually reads: Markdown stripping, lexicon. |
| [engines/](src/podcast_tts/engines/) | `Engine` interface ([base.py](src/podcast_tts/engines/base.py)) and backends: `kokoro` (neural), `say` (macOS, instant, for drafts). |
| [cache.py](src/podcast_tts/cache.py) | Content-addressed per-line WAV cache in `.cache/segments/`. |
| [mixer.py](src/podcast_tts/mixer.py) | Timeline of clips and silences; ffmpeg export with loudness and chapters. |
| [pipeline.py](src/podcast_tts/pipeline.py) | Orchestration and the `Report` (lines, words, cache hits, duration). |
| [models.py](src/podcast_tts/models.py) | Model file locations and download. |
| [cli.py](src/podcast_tts/cli.py) | `podcast` command. |

Design choices:

- **The script is the source of truth.** Everything about an episode (voices, pacing,
  pronunciations) lives in one text file that can be reviewed and versioned.
- **One engine per episode.** Clips share a sample rate, so mixing needs no resampling.
- **The cache is keyed on what is heard.** The key includes the engine identity
  (library version + model file), so upgrading kokoro-onnx or switching variants
  re-voices everything, while editing one line re-voices only that line.
- **Validate before synthesizing.** A missing voice or an empty line fails
  in under a second instead of after ten minutes of rendering.

### Adding an engine

Subclass `Engine` (`identity`, `voices()`, `synthesize()`, optionally
`default_lang()`), return mono float32 at a fixed `sample_rate` with silence trimmed,
and add a factory to `ENGINES` in [engines/\_\_init\_\_.py](src/podcast_tts/engines/__init__.py).
Candidates: Piper (smaller, faster), or a cloud API for higher quality.

## Files

- `models/`: model files (git-ignored). Override the location with `$PODCAST_TTS_HOME`.
- `.cache/segments/`: voiced lines (git-ignored, safe to delete).
- `lexicon.yaml`: global pronunciation fixes.

## Tests

```sh
uv run pytest
```

Tests use a fake engine and need no model files. The export test needs ffmpeg.
