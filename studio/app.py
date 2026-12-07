import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock
from uuid import UUID, uuid4

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .audio import Music, Voice, music_track, voice_options
from .audio_edit import AudioEdit
from .director import SceneRevision, create_storyboard, director_options, regenerate_scene
from .render import JOBS, OUTPUTS, ROOT, available_tools, render, update_job
from .storyboard import ReviewedStoryboard, Storyboard, VideoRequest, Visual

log = logging.getLogger(__name__)
render_slot = Lock()
MAX_AUDIO_BYTES = 64 * 1024 * 1024


@asynccontextmanager
async def lifespan(_app: FastAPI):
    JOBS.mkdir(parents=True, exist_ok=True)
    for path in JOBS.glob("*/job.json"):
        try:
            state = json.loads(path.read_text(encoding="utf-8"))["state"]
        except (OSError, ValueError, KeyError):
            log.warning("Could not read render state at %s", path)
            continue
        if state in {"queued", "running"}:
            update_job(path.parent, "failed", "The studio restarted before this export finished.")
    yield


app = FastAPI(title="Local AI Video Studio", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "[::1]"])
dist = ROOT / "dist"


@app.middleware("http")
async def same_origin_writes(request: Request, call_next):
    origin = request.headers.get("origin")
    if request.method == "POST" and origin and origin != str(request.base_url).rstrip("/"):
        return JSONResponse({"detail": "Open the studio in a local browser tab."}, status_code=403)
    if request.method == "POST" and request.headers.get("sec-fetch-site") == "cross-site":
        return JSONResponse({"detail": "Open the studio in a local browser tab."}, status_code=403)
    return await call_next(request)


@app.get("/api/health")
def health():
    tools = available_tools()
    return {
        "status": "ok", "export_ready": all(tools.values()), "tools": tools,
        "ollama": director_options(), "voices": voice_options(),
    }


@app.post("/api/storyboard", response_model=Storyboard)
def storyboard(request: VideoRequest):
    try:
        return create_storyboard(request)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/scenes/regenerate", response_model=Visual)
def scene_revision(request: SceneRevision):
    return regenerate_scene(request)


def run_job(
    folder: Path, request: VideoRequest, audio: Path | None, voice: Voice, music: Music,
    sound_effects: bool, edit: AudioEdit, reviewed: ReviewedStoryboard | None,
) -> None:
    try:
        render(folder, request, audio, voice, music, sound_effects, edit, reviewed)
        update_job(folder, "complete", "Export ready")
    except Exception as exc:
        log.exception("Render %s failed", folder.name)
        update_job(folder, "failed", str(exc) or "Export failed. Check the studio terminal.")
    finally:
        try:
            if audio:
                audio.unlink(missing_ok=True)
        finally:
            render_slot.release()


@app.post("/api/jobs", status_code=202)
def start_job(
    background: BackgroundTasks, script: str = Form(), aspect: str = Form("16:9"),
    resolution: str = Form("720p"), planner: str = Form("rules"), style: str = Form("stickman"),
    model_tier: str = Form("quality"), voice: Voice = Form("none"), music: Music = Form("none"),
    sound_effects: bool = Form(False),
    audio_edit: str | None = Form(None, max_length=4000),
    reviewed_storyboard: str | None = Form(None, max_length=600_000),
    narration: UploadFile | None = File(None),
):
    try:
        request = VideoRequest(script=script, aspect=aspect, resolution=resolution, planner=planner, style=style, model_tier=model_tier)
        edit = AudioEdit.model_validate_json(audio_edit) if audio_edit is not None else AudioEdit()
        reviewed = ReviewedStoryboard.model_validate_json(reviewed_storyboard) if reviewed_storyboard is not None else None
        if reviewed:
            reviewed.for_script(request.script)
    except ValidationError as exc:
        raise HTTPException(422, exc.errors(include_context=False, include_input=False)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if not narration and (edit.trim_start or edit.trim_end is not None):
        raise HTTPException(422, "Upload a recording before setting trim points.")
    missing = [tool for tool, ready in available_tools().items() if not ready]
    if missing:
        raise HTTPException(503, f"Export needs {', '.join(missing)}. See README.md for setup.")
    if not narration and voice != "none" and not voice_options()[voice]:
        raise HTTPException(503, f"{voice.capitalize()} narration is unavailable. Choose another voice or upload audio.")
    track = music_track(music)
    if track and not track.is_file():
        raise HTTPException(503, "The selected music track is missing.")
    if narration and narration.size is not None and narration.size > MAX_AUDIO_BYTES:
        raise HTTPException(413, "Narration must be 64 MiB or smaller.")
    if not render_slot.acquire(blocking=False):
        raise HTTPException(409, "An export is already running.")
    folder = JOBS / uuid4().hex
    audio = folder / "narration.input" if narration else None
    try:
        folder.mkdir()
        if narration and audio:
            with audio.open("wb") as output:
                for chunk in iter(lambda: narration.file.read(1024 * 1024), b""):
                    if output.tell() + len(chunk) > MAX_AUDIO_BYTES:
                        raise HTTPException(413, "Narration must be 64 MiB or smaller.")
                    output.write(chunk)
        update_job(folder, "queued", "Starting local export")
        background.add_task(run_job, folder, request, audio, voice, music, sound_effects, edit, reviewed)
    except BaseException:
        try:
            if audio:
                audio.unlink(missing_ok=True)
        finally:
            render_slot.release()
        raise
    return {"id": folder.name, "state": "queued", "message": "Starting local export"}


def job_state(job_id: UUID) -> tuple[Path, dict]:
    folder = JOBS / job_id.hex
    try:
        data = json.loads((folder / "job.json").read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise HTTPException(404, "Export was not found.") from exc
    if data["state"] == "complete":
        data["files"] = {name: f"/api/jobs/{job_id.hex}/files/{name}" for name in sorted(OUTPUTS)}
        try:
            qc = json.loads((folder / "qc.json").read_text(encoding="utf-8"))
            if "scenes_reused" in qc:
                data["scenes"] = {"rendered": qc["scenes_rendered"], "reused": qc["scenes_reused"]}
        except (OSError, ValueError, KeyError):
            pass
    return folder, data


@app.get("/api/jobs/{job_id}")
def get_job(job_id: UUID):
    return job_state(job_id)[1]


@app.get("/api/jobs/{job_id}/files/{name}")
def get_file(job_id: UUID, name: str):
    folder, data = job_state(job_id)
    if name not in OUTPUTS or data["state"] != "complete" or not (folder / name).is_file():
        raise HTTPException(404, "Output was not found.")
    return FileResponse(folder / name, filename=name, content_disposition_type="inline")


@app.get("/", include_in_schema=False)
def index():
    if not (dist / "index.html").is_file():
        return JSONResponse({"detail": "Run npm run build to open the studio."}, status_code=503)
    return FileResponse(dist / "index.html")


app.mount("/assets", StaticFiles(directory=dist / "assets", check_dir=False), name="assets")
