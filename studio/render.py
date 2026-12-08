import json
import math
import re
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep

from .audio import MUSIC_REVISION, Music, Voice, cached_narration, music_track, sha256
from .audio_edit import AudioEdit, stretch_cues, target_tempo
from .director import create_storyboard
from .frames import DIST, ROOT, browser_ready, capture_scene_clips, prune_scene_cache
from .images import scene_images
from .sound import write_sound_design
from .storyboard import FPS, ReviewedStoryboard, Storyboard, VideoRequest

JOBS = ROOT / ".studio" / "jobs"
OUTPUTS = {"video.mp4", "captions.srt", "storyboard.json", "qc.json", "manifest.json"}


def write_json(path: Path, payload: dict) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for attempt in range(5):
        try:
            temporary.replace(path)
            return
        except PermissionError as exc:
            # A Windows reader can briefly hold the destination open during a status poll.
            if getattr(exc, "winerror", None) not in {5, 32, 33} or attempt == 4:
                raise
            sleep(.02 * 2 ** attempt)


def update_job(folder: Path, state: str, message: str) -> None:
    write_json(folder / "job.json", {"id": folder.name, "state": state, "message": message})


def available_tools() -> dict[str, bool]:
    return {
        "frontend build": (DIST / "render.html").is_file(),
        "Chromium": browser_ready(),
        "ffmpeg": bool(shutil.which("ffmpeg")),
        "ffprobe": bool(shutil.which("ffprobe")),
    }


def execute(args: list[str], timeout: int = 60) -> str:
    result = subprocess.run(
        args, cwd=ROOT, timeout=timeout, capture_output=True, text=True, encoding="utf-8",
        errors="replace",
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


def supplied_audio_seconds(audio: Path) -> float:
    audio_info = probe(audio, audio_only=True)
    formats = set(audio_info.get("format", {}).get("format_name", "").split(","))
    if not audio_info.get("streams") or not formats.intersection({"wav", "mp3", "mov", "flac", "ogg", "aac"}):
        raise ValueError("Choose a supported audio file (WAV, MP3, M4A, FLAC, OGG, or AAC).")
    seconds = float(audio_info["format"].get("duration", 0))
    if not math.isfinite(seconds) or not 0 < seconds <= 600:
        raise ValueError("Narration must be between 0 and 600 seconds.")
    return seconds


def encode(
    folder: Path, playlist: Path, plan: Storyboard, audio: Path | None, music: Path | None, effects: Path | None,
    edit: AudioEdit,
) -> None:
    seconds = plan.duration_in_frames / plan.fps
    args = ["ffmpeg", "-v", "error", "-nostdin", "-protocol_whitelist", "file,pipe",
            "-f", "concat", "-safe", "0", "-i", str(playlist)]
    if audio:
        args += ["-protocol_whitelist", "file,pipe", "-i", str(audio)]
    if music:
        args += ["-stream_loop", "-1", "-i", str(music)]
    if effects:
        args += ["-i", str(effects)]
    filters = []
    voice_gain = edit.narration_level / 100
    music_gain = edit.music_level / 100 if edit.music_level is not None else (.24 if audio else .48)
    effects_gain = edit.effects_level / 100
    voice_filter = f"aresample=48000,aformat=channel_layouts=stereo,loudnorm=I=-17:TP=-2:LRA=7,aresample=48000,volume={voice_gain},apad"
    if audio and music:
        fade_out = max(0.25, seconds - .55)
        filters = [
            f"[1:a:0]{voice_filter},asplit=2[voice][key]",
            f"[2:a:0]aresample=48000,aformat=channel_layouts=stereo,volume={music_gain},afade=t=in:d=0.25,afade=t=out:st={fade_out:.6f}:d=0.55[bed]",
            "[bed][key]sidechaincompress=threshold=0.018:ratio=6:attack=35:release=280[ducked]",
            "[voice][ducked]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.83:level=0[base]",
        ]
    elif audio:
        filters = [f"[1:a:0]{voice_filter},alimiter=limit=0.88:level=0[base]"]
    elif music:
        fade_out = max(0.25, seconds - .55)
        filters = [f"[1:a:0]volume={music_gain},afade=t=in:d=0.25,afade=t=out:st={fade_out:.6f}:d=0.55,alimiter=limit=0.88:level=0[base]"]
    output_bus = "[base]"
    if effects:
        index = 1 + bool(audio) + bool(music)
        filters += [f"[{index}:a:0]aresample=48000,aformat=channel_layouts=stereo,volume={effects_gain}[effects]"]
        output_bus = "[effects]"
        if audio or music:
            filters += ["[base][effects]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.88:level=0[mix]"]
            output_bus = "[mix]"
    args += ["-map", "0:v:0"]
    if filters:
        args += ["-filter_complex_threads", "2", "-filter_complex", ";".join(filters), "-map", output_bus, "-c:a", "aac", "-b:a", "160k"]
    execute(args + [
        "-t", f"{seconds:.9f}", "-c:v", "copy", "-video_track_timescale", "24000",
        "-movflags", "+faststart", str(folder / "video.mp4"),
    ], timeout=900)


def render(
    folder: Path, request: VideoRequest, audio: Path | None,
    voice: Voice = "none", music: Music = "none", sound_effects: bool = False,
    edit: AudioEdit | None = None, reviewed: ReviewedStoryboard | None = None,
) -> None:
    edit = edit or AudioEdit()
    track = music_track(music) if edit.music_level != 0 else None
    with TemporaryDirectory(prefix="work-", dir=folder) as working:
        work = Path(working)
        timing = {}
        audio_source = None
        if audio:
            update_job(folder, "running", "Checking supplied narration")
            audio_source = {"source": "user-supplied", "rights": "user review required", "sha256": sha256(audio)}
            duration = supplied_audio_seconds(audio)
            if edit.trim_start or edit.trim_end is not None:
                end = edit.trim_end if edit.trim_end is not None else duration
                if edit.trim_start >= duration or end > duration + .02:
                    raise ValueError(f"The audio trim must fit within the {duration:.2f}-second recording.")
                trimmed = work / "trimmed.wav"
                execute([
                    "ffmpeg", "-v", "error", "-nostdin", "-protocol_whitelist", "file,pipe", "-i", str(audio),
                    "-ss", str(edit.trim_start), "-t", str(end - edit.trim_start), "-map", "0:a:0", str(trimmed),
                ], timeout=180)
                audio = trimmed
                duration = supplied_audio_seconds(audio)
            timing["audio_seconds"] = duration
        elif voice != "none":
            update_job(folder, "running", "Generating local narration")
            if not any(char.isalnum() for char in request.script):
                raise ValueError("Add speakable text to the script or choose silent narration.")
            audio, cue_ends, audio_source, aligned, word_starts = cached_narration(
                request.script, voice, work, execute,
                lambda part, total: update_job(folder, "running", f"Generating narration · scene {part} of {total}"),
            )
            timing["caption_ends"] = cue_ends
            timing["narration_aligned"] = aligned
            timing["word_starts"] = word_starts

        if edit.target_seconds is not None:
            if audio:
                update_job(folder, "running", "Fitting narration to the target length")
                natural = timing["caption_ends"][-1] / FPS if "caption_ends" in timing else timing["audio_seconds"]
                target = edit.target_seconds
                tempo = target_tempo(natural, target)
                adjusted = work / "retimed.wav"
                execute([
                    "ffmpeg", "-v", "error", "-nostdin", "-protocol_whitelist", "file,pipe", "-i", str(audio),
                    "-map", "0:a:0", "-af", f"atempo={tempo:.9f},apad", "-t", str(target), str(adjusted),
                ], timeout=180)
                audio = adjusted
                if "caption_ends" in timing:
                    if timing["word_starts"] is not None:
                        timing["word_starts"] = [round(frame * target / natural) if frame is not None else None
                                                 for frame in timing["word_starts"]]
                    timing["caption_ends"] = stretch_cues(timing["caption_ends"], target * FPS)
                else:
                    timing["audio_seconds"] = target
            else:
                timing["target_seconds"] = edit.target_seconds

        update_job(folder, "running", "Planning scenes")
        plan = create_storyboard(request, reviewed=reviewed, **timing)
        matching = scene_images(folder.parent.parent if folder.parent.name == "renders" else None)
        selected_images = {scene.image_id for scene in plan.scenes if scene.image_id}
        if selected_images - matching.keys():
            raise ValueError("A still image used by this storyboard is missing.")
        images = {image_id: matching[image_id] for image_id in sorted(selected_images)}
        write_json(folder / "storyboard.json", plan.model_dump())
        write_captions(folder / "captions.srt", plan)
        effects = work / "effects.wav"
        if not sound_effects or not edit.effects_level or not write_sound_design(plan, effects):
            effects = None
        clips = capture_scene_clips(plan, work, lambda percent: update_job(
            folder, "running", f"Rendering animation · {percent}%",
        ), images)
        audible_audio = audio if edit.narration_level else None
        update_job(folder, "running", f"Assembling video · {clips.reused} scenes reused")
        encode(folder, clips.playlist, plan, audible_audio, track, effects, edit)
        try:
            prune_scene_cache()
        except OSError:
            pass

    update_job(folder, "running", "Checking exported video")
    video_path = folder / "video.mp4"
    info = probe(video_path)
    video = next((stream for stream in info["streams"] if stream["codec_type"] == "video"), {})
    audio_stream = next((stream for stream in info["streams"] if stream["codec_type"] == "audio"), {})
    duration = float(info["format"]["duration"])
    expected = plan.duration_in_frames / plan.fps
    checks = {
        "h264": video.get("codec_name") == "h264",
        "dimensions_match": (video.get("width"), video.get("height")) == (plan.width, plan.height),
        "frame_count_matches": int(video.get("nb_frames", 0)) == plan.duration_in_frames,
        "duration_matches": abs(expected - duration) <= .15,
        "audio_matches_request": audio_stream.get("codec_name") == ("aac" if audible_audio or track or effects else None),
        "caption_safe_area": clips.safe_captions,
    }
    decode = [
        "ffmpeg", "-hide_banner", "-nostdin", "-threads", "4", "-i", str(video_path),
        "-vf", "blackdetect=d=0.12:pix_th=0.035:pic_th=0.97",
    ]
    if audio_stream:
        decode += ["-af", "volumedetect"]
    diagnostics = subprocess.run(
        decode + ["-f", "null", "-"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
        errors="replace", timeout=240, check=True,
    ).stderr
    checks["no_black_sections"] = "black_start:" not in diagnostics
    peak = re.search(r"max_volume:\s*(-?[\d.]+) dB", diagnostics)
    mean = re.search(r"mean_volume:\s*(-?[\d.]+) dB", diagnostics)
    audio_peak = float(peak[1]) if peak else None
    if audio_stream:
        levels = [
            edit.narration_level if audible_audio else 0,
            (edit.music_level if edit.music_level is not None else 24) if track else 0,
            edit.effects_level if effects else 0,
        ]
        level = min(15, max(levels))
        floor = max(-88, -55 + 20 * math.log10(level / 15)) if level else -55
        checks["audio_has_signal_and_headroom"] = bool(peak and mean and floor < float(mean[1]) <= audio_peak < 0)
    write_json(folder / "qc.json", {
        "passed": all(checks.values()), "checks": checks, "duration_seconds": duration,
        "width": video.get("width"), "height": video.get("height"), "has_audio": bool(audio_stream),
        "audio_peak_dbfs": audio_peak,
        "caption_timing": plan.timing,
        "word_aligned_cues": sum(cue.word_starts is not None for scene in plan.scenes for cue in scene.captions),
        "scenes_rendered": clips.rendered,
        "scenes_reused": clips.reused,
        "review": ["Check captions and visuals", "Confirm originality and asset rights"],
    })
    if failed := [name for name, passed in checks.items() if not passed]:
        raise RuntimeError(f"The exported video failed its technical checks: {', '.join(failed)}.")
    music_source = None
    if track:
        music_source = {
            "source": f"https://github.com/Atharva-Kanherkar/chalkboard/blob/{MUSIC_REVISION}/packages/renderer/assets/music/{track.name}",
            "license": "CC0-1.0", "sha256": sha256(track),
        }
    write_json(folder / "manifest.json", {
        "script": {"source": "user-supplied", "rights": "user review required"},
        "visuals": {"source": "built-in vector animation", "style": plan.style, "license": "project LICENSE",
                    "stills": [{**image.metadata(), "sha256": sha256(image.path),
                                "rights": "NASA / US public domain" if image.id == "blue-marble" else (
                                    f"{image.provenance['licence']} · {image.provenance['attribution']}" if image.provenance else "user-supplied")}
                               for image in images.values()]},
        "planner": {"mode": plan.planner, "model": plan.director_model,
                    "provider": plan.director_provider.model_dump() if plan.director_provider else None,
                    "note": plan.planner_note, "prompt_preset": plan.prompt_preset},
        "narration": audio_source,
        "music": music_source,
        "sound_effects": {"source": "built-in synthesized scene cues", "license": "project LICENSE"} if effects else None,
        "audio_edit": edit.model_dump(exclude_none=True),
        "reviewed_storyboard": reviewed is not None,
    })
