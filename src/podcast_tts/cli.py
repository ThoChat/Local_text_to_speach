"""`podcast` command line: check, render, preview, voices, download."""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

from . import engines, mixer, models, paths, pipeline, script, text
from .cache import SegmentCache
from .errors import PodcastError


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        return args.func(args) or 0
    except PodcastError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("interrupted (lines voiced so far are cached)", file=sys.stderr)
        return 130


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="podcast", description="Render two-voice podcast scripts with local neural TTS.")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("check", help="validate a script and estimate its length, without synthesizing")
    p.add_argument("script", type=Path)
    p.add_argument("--lexicon", type=Path, help=f"global lexicon (default: {paths.default_lexicon()})")
    p.set_defaults(func=_check)

    p = sub.add_parser("render", help="render a script to an audio file")
    p.add_argument("script", type=Path)
    p.add_argument("-o", "--output", type=Path, help="output file (.mp3, .m4a, .flac, .wav); default from the script")
    p.add_argument("--variant", choices=list(models.KOKORO_VARIANTS), help="Kokoro model variant (overrides the script)")
    p.add_argument("--lexicon", type=Path, help=f"global lexicon (default: {paths.default_lexicon()})")
    p.add_argument("--fresh", action="store_true", help="re-voice every line instead of reusing the cache")
    p.add_argument("--loudness", type=float, default=-16.0, help="target loudness in LUFS (default: -16)")
    p.add_argument("--no-normalize", action="store_true", help="skip loudness normalization")
    p.add_argument("--play", action="store_true", help="play the result when done (afplay)")
    p.set_defaults(func=_render)

    p = sub.add_parser("preview", help="say one sentence with one voice, to audition voices or pronunciations")
    p.add_argument("text")
    p.add_argument("-v", "--voice", required=True)
    p.add_argument("--engine", default="kokoro", choices=list(engines.ENGINES))
    p.add_argument("--speed", type=float, default=1.0)
    p.add_argument("--lang", help="phonemizer language, e.g. en-us, en-gb, fr-fr (default: from the voice)")
    p.add_argument("--lexicon", type=Path, help=f"global lexicon (default: {paths.default_lexicon()})")
    p.add_argument("-o", "--output", type=Path, help="save instead of playing")
    p.set_defaults(func=_preview)

    p = sub.add_parser("voices", help="list the voices of an engine")
    p.add_argument("--engine", default="kokoro", choices=list(engines.ENGINES))
    p.set_defaults(func=_voices)

    p = sub.add_parser("download", help="download the Kokoro model files")
    p.add_argument("--variant", default=models.DEFAULT_VARIANT, choices=list(models.KOKORO_VARIANTS))
    p.set_defaults(func=_download)
    return parser


def _load_lexicon(path: Path | None) -> dict[str, str]:
    if path is not None and not path.is_file():
        raise PodcastError(f"lexicon not found: {path}")
    return text.load_lexicon(path or paths.default_lexicon())


def _check(args: argparse.Namespace) -> None:
    episode = script.load(args.script)
    engine = engines.create(episode.engine, episode.variant)
    report = pipeline.validate(episode, engine, _load_lexicon(args.lexicon))
    for warning in report.warnings:
        print(f"warning: {warning}", file=sys.stderr)
    chapters = sum(isinstance(e, script.Chapter) for e in episode.events)
    minutes = report.words / pipeline.WORDS_PER_MINUTE
    print(f"ok: {episode.title!r}, {report.lines} lines, {chapters} chapters, {report.words} words, ~{minutes:.1f} min")


def _render(args: argparse.Namespace) -> None:
    episode = script.load(args.script)
    engine = engines.create(episode.engine, args.variant or episode.variant)
    output = args.output or episode.output
    report = pipeline.render(
        episode, engine, output,
        lexicon=_load_lexicon(args.lexicon),
        cache=SegmentCache(),
        fresh=args.fresh,
        loudness=None if args.no_normalize else args.loudness,
    )  # fmt: skip
    for warning in report.warnings:
        print(f"warning: {warning}", file=sys.stderr)
    print(
        f"wrote {output} ({report.duration / 60:.1f} min, {len(report.chapters)} chapters; "
        f"lines: {report.synthesized} voiced, {report.cached} from cache)"
    )
    if args.play:
        subprocess.run(["afplay", str(output)])


def _preview(args: argparse.Namespace) -> None:
    engine = engines.create(args.engine)
    if args.voice not in engine.voices():
        raise PodcastError(f"voice {args.voice!r} not available (see: uv run podcast voices --engine {args.engine})")
    spoken = text.compile_lexicon(_load_lexicon(args.lexicon))(text.clean(args.text))
    audio = engine.synthesize(spoken, args.voice, args.speed, args.lang or engine.default_lang(args.voice))
    if args.output:
        mixer.export(audio, engine.sample_rate, args.output, title=args.text, loudness=None)
        print(f"wrote {args.output}")
        return
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "preview.wav"
        mixer.export(audio, engine.sample_rate, wav, title=args.text, loudness=None)
        subprocess.run(["afplay", str(wav)])


def _voices(args: argparse.Namespace) -> None:
    for voice in engines.create(args.engine).voices():
        print(voice)


def _download(args: argparse.Namespace) -> None:
    fetched = models.download_kokoro(args.variant)
    model, voices = models.kokoro_paths(args.variant)
    print(f"{'downloaded' if fetched else 'already present'}: {model.name}, {voices.name} in {model.parent}")


if __name__ == "__main__":
    raise SystemExit(main())
