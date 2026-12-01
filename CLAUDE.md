# podcast-tts

Local tool that renders two-voice podcast scripts with Kokoro TTS. Architecture
and script format: README.md. Run everything through `uv run` (Python 3.13 env in `.venv`).

## Workflow for producing an episode

1. Read the source material (paper, notebook, results) first. Every factual claim
   in the script must come from it; do not fill gaps with plausible-sounding facts.
2. Write `episodes/<slug>.md` in the script format.
3. `uv run podcast check episodes/<slug>.md` until it reports `ok`; use the word
   count to hit the target length (about 160 words per minute).
4. `uv run podcast render episodes/<slug>.md`, then report the output path and duration.
5. For a word that sounds wrong: audition fixes with `uv run podcast preview "..." -v <voice>`,
   then add the fix to the episode `lexicon:` (episode-specific) or `lexicon.yaml` (general).

## Writing for the ear

- Short sentences, one idea per sentence. Listeners can't re-read.
- Give the hosts roles: one explains, the other asks what a listener would ask,
  summarizes, or pushes back. Avoid both hosts agreeing in turn ("Exactly!", "Great point!").
- Turns of 1–4 sentences; long monologues lose the podcast feel.
- No tables, bullet lists, URLs, code, equations or parentheses in spoken text.
  Say what an equation means, not its symbols.
- Spell out symbols and units the TTS may misread: "60 centimetres", "the 90th percentile",
  "about two thirds", not "60 cm", "p90", "~0.66".
- Round numbers to what the listener needs. Give one or two figures per turn, not five.
- Acronyms: expand at first use, then add a lexicon entry if they must be spelled
  ("JPS: J P S") or pronounced as a word.
- Use `# headings` for chapters (one every few minutes) and `[pause 1]` before a key result.
- Open with what the episode answers; close with a recap of the two or three takeaways.

## Code conventions

- `uv run pytest` must pass; tests use a fake engine (no model needed).
- New TTS backends implement `engines/base.py:Engine` and register in `engines/__init__.py`.
- Anything that changes how the same text sounds must be part of `Engine.identity`
  (it is in the cache key).
