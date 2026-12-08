import base64
import hashlib
import importlib.util
import json
import os
import subprocess
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit

from .images import SceneImage
from .storyboard import Scene, Storyboard

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
ORIGIN = "http://studio-render.invalid"
CACHE = ROOT / ".studio" / "scene-cache"
CACHE_LIMIT = 2 * 1024 ** 3
VIDEO_SETTINGS = (
    "-an", "-c:v", "libx264", "-threads", "3", "-preset", "veryfast",
    "-crf", "19", "-pix_fmt", "yuv420p", "-video_track_timescale", "24000",
)


@dataclass
class SceneClips:
    playlist: Path
    safe_captions: bool
    rendered: int
    reused: int


def chromium_path() -> Path | None:
    override = os.environ.get("STUDIO_BROWSER")
    if override:
        path = Path(override)
        return path if path.is_file() else None
    for key in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        if root := os.environ.get(key):
            for relative in ("Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe"):
                path = Path(root) / relative
                if path.is_file():
                    return path
    return None


def browser_ready() -> bool:
    if importlib.util.find_spec("playwright") is None:
        return False
    if chromium_path():
        return True
    if os.environ.get("STUDIO_BROWSER"):
        return False
    cache = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH", ROOT / ".studio" / "browser"))
    return any(cache.glob("chromium_headless_shell-*/**/chrome-headless-shell*"))


def local_scene(scene: Scene) -> Scene:
    return scene.model_copy(update={
        "id": "scene",
        "start": 0,
        "end": scene.end - scene.start,
        "captions": [
            cue.model_copy(update={"start": cue.start - scene.start, "end": cue.end - scene.start,
                                   "word_starts": [frame - scene.start for frame in cue.word_starts] if cue.word_starts else None})
            for cue in scene.captions
        ],
    })


def renderer_revision() -> str:
    signature = hashlib.sha256(repr(VIDEO_SETTINGS).encode())
    # Vite puts content-hashed renderer entry and shared bundle names in this HTML.
    signature.update((DIST / "render.html").read_bytes())
    return signature.hexdigest()


def scene_key(scene: Scene, plan: Storyboard, revision: str, image_hash: str | None = None) -> str:
    payload = (revision, plan.style, plan.caption_look, plan.width, plan.height, plan.fps, image_hash, local_scene(scene).model_dump(exclude={"queries"}))
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def serve_bundle(route, images: dict[str, SceneImage]):
    url = urlsplit(route.request.url)
    if url.netloc == "studio-render.invalid":
        if url.path == "/render.html":
            route.fulfill(path=DIST / "render.html", content_type="text/html")
            return
        if url.path.startswith("/stills/"):
            image = images.get(url.path.removeprefix("/stills/"))
            if image:
                route.fulfill(path=image.path, content_type=image.media_type)
                return
        if url.path.startswith("/assets/"):
            asset = DIST / "assets" / Path(url.path).name
            if asset.is_file() and asset.suffix == ".js":
                route.fulfill(path=asset, content_type="application/javascript")
                return
    route.abort()


def encode_scene(page, cdp, plan: Storyboard, clip: Path, deadline: float, progress) -> bool:
    scene = plan.scenes[0]
    cue_starts = {cue.start for cue in scene.captions}
    animated_text = plan.style == "kinetic_typography" or plan.caption_look in {"karaoke", "pop", "one_word"}
    safe = True
    page.evaluate("(plan) => window.setStoryboard(plan)", plan.model_dump())
    if scene.image_id:
        page.evaluate("window.drawFrame(0)")
        page.evaluate("() => document.querySelector('[data-scene-image]').decode()")
    args = [
        "ffmpeg", "-v", "error", "-nostdin", "-y", "-framerate", str(plan.fps),
        "-f", "image2pipe", "-c:v", "mjpeg", "-i", "pipe:0", *VIDEO_SETTINGS, str(clip),
    ]
    log = clip.with_suffix(".log")
    options = {"format": "jpeg", "quality": 94, "optimizeForSpeed": True}
    with log.open("wb") as errors, subprocess.Popen(args, cwd=ROOT, stdin=subprocess.PIPE, stderr=errors) as process:
        try:
            for frame in range(scene.end):
                if monotonic() >= deadline:
                    raise RuntimeError("Rendering exceeded 30 minutes. Try 720p or a shorter script.")
                frame_safe = page.evaluate("(frame) => window.drawFrame(frame)", frame)
                if animated_text or frame in cue_starts:
                    safe &= frame_safe
                jpeg = cdp.send("Page.captureScreenshot", options)["data"]
                process.stdin.write(base64.b64decode(jpeg))
                progress(frame + 1)
            process.stdin.close()
            if process.wait(timeout=120):
                raise RuntimeError("FFmpeg could not encode the scene.")
        except BrokenPipeError as exc:
            raise RuntimeError(f"FFmpeg stopped while encoding a scene. {log.read_text(encoding='utf-8', errors='replace')[-800:]}") from exc
        finally:
            if process.poll() is None:
                process.kill()
    return safe


def capture_scene_clips(plan: Storyboard, folder: Path, progress, images: dict[str, SceneImage] | None = None) -> SceneClips:
    os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(ROOT / ".studio" / "browser"))
    from playwright.sync_api import sync_playwright

    CACHE.mkdir(parents=True, exist_ok=True)
    revision = renderer_revision()
    images = images or {}
    hashes = {image_id: hashlib.sha256(image.path.read_bytes()).hexdigest() for image_id, image in images.items()}
    deadline = monotonic() + 1800
    processed = rendered = reused = 0
    last_percent = -1
    caption_safe = True
    playlist = folder / "scenes.ffconcat"
    lines = ["ffconcat version 1.0"]

    def report(frames):
        nonlocal last_percent
        percent = (processed + frames) * 100 // plan.duration_in_frames
        if percent != last_percent:
            last_percent = percent
            progress(percent)

    def open_browser(stack):
        playwright = stack.enter_context(sync_playwright())
        path = chromium_path()
        browser = playwright.chromium.launch(executable_path=str(path) if path else None)
        stack.callback(browser.close)
        page = browser.new_page(viewport={"width": plan.width, "height": plan.height})
        page.route("**/*", lambda route: serve_bundle(route, images))
        page.goto(f"{ORIGIN}/render.html")
        page.wait_for_function("typeof window.drawFrame === 'function'")
        return page, page.context.new_cdp_session(page)

    with ExitStack() as stack:
        browser = None
        for index, scene in enumerate(plan.scenes):
            local = local_scene(scene)
            key = scene_key(scene, plan, revision, hashes.get(scene.image_id))
            clip = CACHE / f"{key}.mp4"
            if clip.is_file():
                os.utime(clip, None)
                reused += 1
            else:
                if browser is None:
                    browser = open_browser(stack)
                temporary = folder / f"scene-{index}.mp4"
                one_scene = plan.model_copy(update={"scenes": [local], "duration_in_frames": local.end})
                safe = encode_scene(*browser, one_scene, temporary, deadline, report)
                caption_safe &= safe
                if safe:
                    temporary.replace(clip)
                else:
                    clip = temporary
                rendered += 1
            processed += local.end
            report(0)
            escaped = clip.resolve().as_posix().replace("'", "'\\''")
            lines += [f"file '{escaped}'", f"duration {local.end / plan.fps:.9f}"]
    playlist.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return SceneClips(playlist, caption_safe, rendered, reused)


def prune_scene_cache() -> None:
    entries = [(path.stat(), path) for path in CACHE.glob("*.mp4")]
    size = sum(stat.st_size for stat, _ in entries)
    for stat, path in sorted(entries, key=lambda entry: entry[0].st_mtime):
        if size <= CACHE_LIMIT:
            return
        try:
            path.unlink()
            size -= stat.st_size
        except OSError:
            continue
