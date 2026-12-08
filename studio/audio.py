import hashlib
import importlib.util
import json
import os
import re
import shutil
import wave
from collections.abc import Callable
from difflib import SequenceMatcher
from pathlib import Path
from typing import Literal

from .storyboard import FPS, caption_chunks, script_groups

ROOT = Path(__file__).resolve().parent.parent
NARRATION_CACHE = ROOT / ".studio" / "narration-cache"
NARRATION_CACHE_LIMIT = 512 * 1024 ** 2
Music = Literal["none", "calm", "upbeat", "wonder", "piano"]
Voice = Literal["none", "windows", "kokoro", "kokoro_michael", "kokoro_emma"]
MUSIC_REVISION = "1a37083c1955e1df845a9c02736b7c1ebf3c28c3"
KOKORO_RELEASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/tag"
KOKORO_VOICES = {
    "kokoro": ("af_heart", "en-us"),
    "kokoro_michael": ("am_michael", "en-us"),
    "kokoro_emma": ("bf_emma", "en-gb"),
}


def sha256(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def music_track(name: Music) -> Path | None:
    return None if name in {"none", "piano"} else ROOT / "assets" / "music" / f"{name}.mp3"


def kokoro_files() -> tuple[Path, Path]:
    directory = Path(os.environ.get("STUDIO_KOKORO_DIR", ROOT / ".studio" / "models" / "kokoro"))
    original = directory / "kokoro-v1.0.int8.onnx"
    upgraded = directory / "timed" / "kokoro-v1.0.onnx"
    return upgraded if upgraded.is_file() else original, directory / "voices-v1.0.bin"


def voice_options() -> dict[str, bool]:
    kokoro_ready = importlib.util.find_spec("kokoro_onnx") is not None and all(path.is_file() for path in kokoro_files())
    return {
        "windows": os.name == "nt" and bool(shutil.which("powershell.exe")),
        **dict.fromkeys(KOKORO_VOICES, kokoro_ready),
    }


def speech_boundaries(
    words: list[str], chunks: list[list[str]], timings, duration: float,
    phonemize: Callable[[str], str] | None = None,
) -> list[float] | None:
    if len(chunks) == 1:
        return [duration]
    units = [unit for unit in timings for _ in unit.phoneme]
    spoken = list(re.finditer(r"\S+", "".join(unit.phoneme for unit in timings)))
    compact = [unit for unit in timings if not unit.phoneme.isspace()]
    realized = "".join(unit.phoneme for unit in compact)
    boundaries = []
    count = 0
    for chunk in chunks[:-1]:
        count += len(chunk)
        if len(spoken) == len(words):
            boundaries.append(units[spoken[count].start()].start)
        elif phonemize and compact:
            # Spoken text can fuse neighbors such as "for a". Match the source
            # prefix against the realized phonemes before falling back to short readouts.
            prefix = "".join(phonemize(" ".join(words[:count])).split())
            if not prefix:
                return None
            matches = SequenceMatcher(None, prefix, realized[:len(prefix) + 6], autojunk=False).get_matching_blocks()[:-1]
            if not matches or sum(block.size for block in matches) < .82 * len(prefix):
                return None
            last = matches[-1]
            if last.a + last.size < len(prefix) - 2 or last.b + last.size >= len(compact):
                return None
            boundaries.append(compact[last.b + last.size].start)
        else:
            return None
    boundaries.append(duration)
    return boundaries if all(end - start >= 1 / FPS for start, end in zip([0, *boundaries], boundaries)) else None


def measured_word_starts(timings, word_count: int, offset_seconds: float) -> list[int | None]:
    units = [unit for unit in timings for _ in unit.phoneme]
    spoken = list(re.finditer(r"\S+", "".join(unit.phoneme for unit in timings)))
    if len(spoken) != word_count:
        return [None] * word_count
    return [round((offset_seconds + units[word.start()].start) * FPS) for word in spoken]


def windows_word_starts(phrase: str, timings: Path, offset_seconds: float) -> list[int | None]:
    spans = [(len(phrase[:word.start()].encode("utf-16-le")) // 2, len(phrase[:word.end()].encode("utf-16-le")) // 2)
             for word in re.finditer(r"\S+", phrase)]
    starts = [None] * len(spans)
    try:
        for event in timings.read_text(encoding="utf-8").splitlines():
            position, ticks = map(int, event.split(","))
            if ticks < 0:
                continue
            for index, (start, end) in enumerate(spans):
                if start <= position < end and starts[index] is None:
                    starts[index] = round((offset_seconds + ticks / 10_000_000) * FPS)
    except (OSError, ValueError):
        return [None] * len(spans)
    return starts


def kokoro_narration(groups: list[list[str]], voice: Voice, output_path: Path, progress=None):
    import numpy as np
    import onnxruntime
    from kokoro_onnx import Kokoro

    model, voices = kokoro_files()
    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = 4
    options.inter_op_num_threads = 1
    session = onnxruntime.InferenceSession(str(model), sess_options=options, providers=["CPUExecutionProvider"])
    engine = Kokoro.from_session(session, str(voices))
    voice_id, language = KOKORO_VOICES[voice]
    use_timings = engine.has_timings
    cue_ends = []
    word_starts = []
    aligned = use_timings
    with wave.open(str(output_path), "wb") as output:
        output.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
        for position, group in enumerate(groups, 1):
            if progress and (position == 1 or position % max(1, len(groups) // 20) == 0):
                progress(position, len(groups))
            chunks = caption_chunks(group)
            if use_timings:
                samples, rate, timings = engine.create_timed(
                    " ".join(group), voice=voice_id, lang=language, sentence_pause=0, clause_pause=.09,
                )
                bounds = speech_boundaries(
                    group, chunks, timings, len(samples) / rate,
                    lambda prefix: engine.tokenizer.phonemize(prefix, language),
                )
                if bounds is not None:
                    offset = output.getnframes()
                    output.writeframesraw((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
                    output.writeframesraw(bytes(round(rate * .16) * 2))
                    cue_ends.extend(round((offset / rate + end) * FPS) for end in bounds[:-1])
                    cue_ends.append(round(output.getnframes() * FPS / rate))
                    word_starts.extend(measured_word_starts(timings, len(group), offset / rate))
                    continue
            aligned = False
            word_starts.extend([None] * len(group))
            for index, chunk in enumerate(chunks):
                samples, rate = engine.create(" ".join(chunk), voice=voice_id, lang=language)
                output.writeframesraw((np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes())
                output.writeframesraw(bytes(round(rate * (.16 if index == len(chunks) - 1 else .07)) * 2))
                cue_ends.append(round(output.getnframes() * FPS / rate))
    release = "model-files-v1.1" if use_timings else "model-files-v1.0"
    return cue_ends, {
        "source": f"{KOKORO_RELEASE}/{release}", "engine": "Kokoro ONNX", "voice": voice_id,
        "language": language,
        "license": "Apache-2.0 model", "model_sha256": sha256(model), "voices_sha256": sha256(voices),
    }, aligned, word_starts


def synthesize(script: str, voice: Voice, directory: Path, execute, progress=None, *, authored: bool = False):
    script_lines = script_groups(script, authored=authored)
    output_path = directory / "narration.wav"
    if voice in KOKORO_VOICES:
        ends, provenance, aligned, word_starts = kokoro_narration(script_lines, voice, output_path, progress)
        provenance["sha256"] = sha256(output_path)
        return output_path, ends, provenance, aligned, word_starts

    groups = [caption_chunks(words) for words in script_lines]
    phrases = [" ".join(chunk) for group in groups for chunk in group]
    pauses = [.16 if index == len(group) - 1 else .07 for group in groups for index in range(len(group))]
    source = directory / "phrases.json"
    source.write_text(json.dumps(phrases, ensure_ascii=False), encoding="utf-8")
    voice_name = execute([
        "powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
        "-File", str(ROOT / "studio" / "voice.ps1"), str(source), str(directory),
    ], timeout=180).strip()
    cue_ends = []
    word_starts = []
    with wave.open(str(output_path), "wb") as output:
        for index, pause in enumerate(pauses):
            with wave.open(str(directory / f"{index:04}.wav"), "rb") as clip:
                channels, width, rate = clip.getnchannels(), clip.getsampwidth(), clip.getframerate()
                if index == 0:
                    output.setparams((channels, width, rate, 0, "NONE", "not compressed"))
                word_starts.extend(windows_word_starts(phrases[index], directory / f"{index:04}.timing", output.getnframes() / rate))
                output.writeframesraw(clip.readframes(clip.getnframes()))
                output.writeframesraw(bytes(round(rate * pause) * channels * width))
                cue_ends.append(round(output.getnframes() * FPS / rate))
    provenance = {
        "source": "Windows System.Speech", "voice": voice_name,
        "rights": "installed Windows voice", "sha256": sha256(output_path),
    }
    return output_path, cue_ends, provenance, False, word_starts


def cached_narration(script: str, voice: Voice, directory: Path, execute, progress=None, *, authored: bool = False):
    if voice not in KOKORO_VOICES:
        return synthesize(script, voice, directory, execute, authored=authored)
    signature = hashlib.sha256(script.encode() + b"\0" + voice.encode())
    if authored:
        signature.update(b"\0authored-scenes")
    for path in (*kokoro_files(), Path(__file__), Path(__file__).with_name("storyboard.py")):
        stat = path.stat()
        signature.update(f"\0{path}:{stat.st_size}:{stat.st_mtime_ns}".encode())
    key = signature.hexdigest()
    NARRATION_CACHE.mkdir(parents=True, exist_ok=True)
    waveform = NARRATION_CACHE / f"{key}.wav"
    metadata = waveform.with_suffix(".json")
    try:
        record = json.loads(metadata.read_text(encoding="utf-8"))
        os.utime(waveform, None)
        return waveform, record["ends"], record["provenance"], record["aligned"], record["word_starts"]
    except (OSError, ValueError, KeyError):
        pass

    output, ends, provenance, aligned, word_starts = synthesize(script, voice, directory, execute, progress, authored=authored)
    try:
        record = directory / "narration-cache.json"
        record.write_text(json.dumps({"ends": ends, "provenance": provenance, "aligned": aligned, "word_starts": word_starts}), encoding="utf-8")
        shutil.copyfile(output, directory / "narration-cache.wav")
        (directory / "narration-cache.wav").replace(waveform)
        record.replace(metadata)
        entries = [(item.stat(), item) for item in NARRATION_CACHE.glob("*.wav")]
        size = sum(stat.st_size for stat, _ in entries)
        for stat, path in sorted(entries, key=lambda entry: entry[0].st_mtime):
            if size <= NARRATION_CACHE_LIMIT:
                break
            if path != waveform:
                path.unlink()
                path.with_suffix(".json").unlink(missing_ok=True)
                size -= stat.st_size
    except OSError:
        pass
    return output, ends, provenance, aligned, word_starts
