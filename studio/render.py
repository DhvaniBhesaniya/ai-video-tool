import hashlib
import json
import math
import os
import shutil
import subprocess
from pathlib import Path

from .storyboard import Storyboard, VideoRequest, make_storyboard

ROOT = Path(__file__).resolve().parent.parent
JOBS = ROOT / ".studio" / "jobs"
OUTPUTS = {"video.mp4", "captions.srt", "storyboard.json", "qc.json", "manifest.json"}


def write_json(path: Path, payload: dict) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def update_job(folder: Path, state: str, message: str) -> None:
    write_json(folder / "job.json", {"id": folder.name, "state": state, "message": message})


def available_tools() -> dict[str, bool]:
    return {
        "node": bool(shutil.which("node")),
        "remotion": (ROOT / "node_modules" / "@remotion" / "renderer" / "package.json").is_file(),
        "ffmpeg": bool(shutil.which("ffmpeg")),
        "ffprobe": bool(shutil.which("ffprobe")),
    }


def execute(args: list[str], timeout: int = 60) -> str:
    result = subprocess.run(
        args, cwd=ROOT, timeout=timeout, capture_output=True, text=True, encoding="utf-8",
        errors="replace", env={**os.environ, "REMOTION_DISABLE_TELEMETRY": "1"},
    )
    if result.returncode:
        raise RuntimeError(f"{Path(args[0]).name} failed. {(result.stderr or result.stdout)[-1200:].strip()}")
    return result.stdout


def probe(path: Path, *, audio_only: bool = False) -> dict:
    args = ["ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe"]
    if audio_only:
        args += ["-select_streams", "a:0"]
    return json.loads(execute(args + ["-show_format", "-show_streams", "-of", "json", str(path)]))


def stamp(frame: int, fps: int) -> str:
    seconds, ms = divmod(round(frame * 1000 / fps), 1000)
    minutes, second = divmod(seconds, 60)
    hours, minute = divmod(minutes, 60)
    return f"{hours:02}:{minute:02}:{second:02},{ms:03}"


def write_captions(path: Path, plan: Storyboard) -> None:
    cues = (caption for scene in plan.scenes for caption in scene.captions)
    path.write_text("\n".join(
        f"{index}\n{stamp(cue.start, plan.fps)} --> {stamp(cue.end, plan.fps)}\n{cue.text}\n"
        for index, cue in enumerate(cues, 1)
    ), encoding="utf-8")


def render(folder: Path, request: VideoRequest, audio: Path | None) -> None:
    audio_seconds = None
    audio_source = None
    if audio:
        update_job(folder, "running", "Checking supplied narration")
        audio_info = probe(audio, audio_only=True)
        formats = set(audio_info.get("format", {}).get("format_name", "").split(","))
        if not audio_info.get("streams") or not formats.intersection({"wav", "mp3", "mov", "flac", "ogg", "aac"}):
            raise ValueError("Choose a supported audio file (WAV, MP3, M4A, FLAC, OGG, or AAC).")
        audio_seconds = float(audio_info["format"].get("duration", 0))
        if not math.isfinite(audio_seconds) or not 0 < audio_seconds <= 600:
            raise ValueError("Narration must be between 0 and 600 seconds.")
        with audio.open("rb") as handle:
            audio_source = {"source": "user-supplied", "rights": "user review required",
                            "sha256": hashlib.file_digest(handle, "sha256").hexdigest()}

    plan = make_storyboard(request, audio_seconds)
    write_json(folder / "storyboard.json", plan.model_dump())
    write_captions(folder / "captions.srt", plan)
    update_job(folder, "running", "Rendering stickman animation")
    video_path = folder / "video.mp4"
    animation_path = folder / "animation.mp4" if audio else video_path
    execute(["node", "renderer/render.mjs", str(folder / "storyboard.json"), str(animation_path)], timeout=1200)
    if audio:
        update_job(folder, "running", "Mixing supplied narration")
        execute([
            "ffmpeg", "-v", "error", "-nostdin", "-i", str(animation_path),
            "-protocol_whitelist", "file,pipe", "-i", str(audio), "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-af", "apad",
            "-shortest", "-movflags", "+faststart", str(video_path),
        ], timeout=180)
        animation_path.unlink()

    update_job(folder, "running", "Checking exported video")
    info = probe(video_path)
    video = next((stream for stream in info["streams"] if stream["codec_type"] == "video"), {})
    has_audio = any(stream["codec_type"] == "audio" for stream in info["streams"])
    duration = float(info["format"]["duration"])
    expected = plan.duration_in_frames / plan.fps
    checks = {
        "h264": video.get("codec_name") == "h264",
        "dimensions_match": (video.get("width"), video.get("height")) == (plan.width, plan.height),
        "duration_matches": abs(expected - duration) <= .15,
        "audio_matches_request": has_audio == (audio is not None),
    }
    write_json(folder / "qc.json", {
        "passed": all(checks.values()), "checks": checks, "duration_seconds": duration,
        "width": video.get("width"), "height": video.get("height"), "has_audio": has_audio,
        "caption_timing": "estimated by word count; review against spoken words" if audio else "estimated by word count",
        "review": ["Check captions and visuals", "Confirm originality and asset rights", "Review disclosure requirements for your publishing platform"],
    })
    if not all(checks.values()):
        raise RuntimeError("The exported video failed its technical checks.")
    write_json(folder / "manifest.json", {
        "script": {"source": "user-supplied", "rights": "user review required"},
        "visuals": {"source": "built-in Stickman vector templates", "license": "project LICENSE"},
        "narration": audio_source,
        "music": None,
    })
