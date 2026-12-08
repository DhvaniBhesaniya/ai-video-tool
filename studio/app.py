import base64
import json
import logging
import subprocess
from contextlib import asynccontextmanager
from pathlib import Path
from threading import Lock
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import BackgroundTasks, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field, ValidationError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import assets, director, directions, generate, prompt_script
from .ai_providers import DefaultProvider, ProviderError, ProviderSave, ProviderTest
from .audio import Music, Voice, music_track, voice_options
from .audio_edit import AudioEdit
from .director import SceneRevision, create_storyboard, director_options, regenerate_scene
from .images import save_image, scene_images
from .projects import DraftUpdate, LegacyImport, MAX_AUDIO_BYTES, NamedItem, NewVideo, RecordingId, Workspace, now, render_summary
from .prompt_library import get_reference, search_references, studio_presets
from .render import JOBS, OUTPUTS, ROOT, available_tools, render, render_audio_preview, update_job, write_json
from .storyboard import CaptionLook, ImageId, ProviderId, Query as SearchPhrase, ReviewedStoryboard, StrictModel, Storyboard, VideoRequest, Visual

log = logging.getLogger(__name__)
render_slot = Lock()
workspace = Workspace(ROOT / ".studio" / "projects", JOBS)
video_route = "/api/projects/{project_id}/videos/{video_id}"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    JOBS.mkdir(parents=True, exist_ok=True)
    for path in (*JOBS.glob("*/job.json"), *workspace.render_folders()):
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


@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, exception: RequestValidationError):
    details = [{key: error[key] for key in ("loc", "msg", "type")} for error in exception.errors()]
    return JSONResponse({"detail": details}, status_code=422)


@app.exception_handler(ProviderError)
async def provider_error(_request: Request, exception: ProviderError):
    return JSONResponse({"detail": str(exception)}, status_code=422)


@app.middleware("http")
async def same_origin_writes(request: Request, call_next):
    origin = request.headers.get("origin")
    writes = request.method not in {"GET", "HEAD", "OPTIONS"}
    if writes and origin and origin != str(request.base_url).rstrip("/"):
        return JSONResponse({"detail": "Open the studio in a local browser tab."}, status_code=403)
    if writes and request.headers.get("sec-fetch-site") == "cross-site":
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


@app.post("/api/brief")
def write_from_brief(request: director.BriefRequest):
    return director.draft_script(request)


@app.post("/api/scenes/regenerate", response_model=Visual)
def scene_revision(request: SceneRevision):
    return regenerate_scene(request)


@app.get("/api/prompts/presets")
def list_prompt_presets():
    return studio_presets()


@app.get("/api/prompts/references")
def list_reference_prompts(category: str | None = Query(None, max_length=20), q: str = Query("", max_length=100),
                           offset: int = Query(0, ge=0)):
    return search_references(category, q, offset)


@app.get("/api/prompts/references/{slug}")
def reference_prompt(slug: str):
    result = get_reference(slug)
    if result is None:
        raise HTTPException(404, "This source prompt is unavailable.")
    return result


@app.get("/api/ai/providers")
def ai_providers():
    return director.provider_store.public(director.provider_store.read())


@app.post("/api/ai/providers", status_code=201)
def new_provider(request: ProviderSave):
    return director.provider_store.save(None, request)


@app.put("/api/ai/providers/{provider_id}")
def update_provider(provider_id: ProviderId, request: ProviderSave):
    return director.provider_store.save(provider_id, request)


@app.delete("/api/ai/providers/{provider_id}")
def delete_provider(provider_id: ProviderId):
    return director.provider_store.remove(provider_id)


@app.post("/api/ai/default")
def set_default_provider(request: DefaultProvider):
    return director.provider_store.set_default(request.id)


@app.post("/api/ai/models")
def discover_models(request: ProviderTest):
    return {"models": director.provider_store.candidate(request).models()}


@app.post("/api/ai/test")
def test_ai_provider(request: ProviderTest):
    return director.test_provider(director.provider_store.candidate(request))


@app.get("/api/projects")
def list_projects():
    return workspace.projects()


@app.post("/api/projects", status_code=201)
def create_project(request: NamedItem):
    return workspace.create_project(request.name)[1]


@app.patch("/api/projects/{project_id}")
def rename_project(project_id: UUID, request: NamedItem):
    return workspace.rename_project(project_id, request.name)


@app.delete("/api/projects/{project_id}")
def delete_project(project_id: UUID):
    return workspace.remove_project(project_id)


@app.get("/api/projects/{project_id}/videos")
def list_videos(project_id: UUID):
    return workspace.videos(project_id)


@app.post("/api/projects/{project_id}/videos", status_code=201)
def create_video(project_id: UUID, request: NewVideo):
    return workspace.create_video(project_id, request)


@app.get(video_route)
def load_video(project_id: UUID, video_id: UUID):
    return workspace.load_video(project_id, video_id)


@app.patch(video_route)
def rename_video(project_id: UUID, video_id: UUID, request: NamedItem):
    return workspace.rename_video(project_id, video_id, request.name)


@app.delete(video_route)
def delete_video(project_id: UUID, video_id: UUID):
    return workspace.remove_video(project_id, video_id)


@app.put(video_route + "/draft")
def save_draft(project_id: UUID, video_id: UUID, request: DraftUpdate):
    with workspace.lock:
        return workspace.update_draft(workspace.video(project_id, video_id), request)


@app.post(video_route + "/recording", status_code=201)
def upload_recording(project_id: UUID, video_id: UUID, recording: UploadFile = File()):
    with workspace.lock:
        folder = workspace.video(project_id, video_id)
        return workspace.upload_recording(folder, recording.filename or "Recording", recording.file)


@app.get(video_route + "/images")
def list_images(project_id: UUID, video_id: UUID):
    return [image.metadata() for image in scene_images(workspace.video(project_id, video_id)).values()]


@app.post(video_route + "/images", status_code=201)
def upload_image(project_id: UUID, video_id: UUID, image: UploadFile = File()):
    with workspace.lock:
        video = workspace.video(project_id, video_id)
        try:
            return save_image(video, image.filename or "Uploaded image", image.file).metadata()
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc


@app.get(video_route + "/images/{image_id}")
def get_image(project_id: UUID, video_id: UUID, image_id: ImageId):
    image = scene_images(workspace.video(project_id, video_id)).get(image_id)
    if not image:
        raise HTTPException(404, "Scene image was not found.")
    return FileResponse(image.path, media_type=image.media_type, headers={"X-Content-Type-Options": "nosniff"})


class StockQuery(StrictModel):
    queries: list[SearchPhrase] = Field(min_length=1, max_length=3)
    aspect: str = Field(default="16:9", pattern=r"^(?:16:9|9:16)$")
    include_wikimedia: bool = False
    commercial_only: bool = True


class StockScene(StrictModel):
    id: str = Field(max_length=40)
    queries: list[SearchPhrase] = Field(default_factory=list, max_length=4)


class StockFill(StrictModel):
    scenes: list[StockScene] = Field(min_length=1, max_length=300)
    aspect: str = Field(default="16:9", pattern=r"^(?:16:9|9:16)$")
    include_wikimedia: bool = False
    commercial_only: bool = True


class StockPick(StrictModel):
    provider: str = Field(max_length=20)
    id: str = Field(max_length=80)
    title: str = Field(max_length=200)
    author: str = Field(max_length=200)
    page_url: str = Field(max_length=500)
    preview_url: str = Field(default="", max_length=800)
    download_urls: list[str] = Field(min_length=1, max_length=3)
    width: int = 0
    height: int = 0
    licence: str = Field(max_length=100)
    licence_url: str = Field(default="", max_length=500)
    commercial_ok: bool
    attribution: str = Field(max_length=400)
    query: str = Field(default="", max_length=80)
    score: float = 0.0
    notes: list[str] = Field(default_factory=list, max_length=4)
    rank: int = Field(default=0, ge=0, le=1000)


def stock_providers(include_wikimedia: bool) -> tuple[str, ...]:
    return (*assets.AUTO_PROVIDERS, *(assets.DOCUMENTARY_PROVIDERS if include_wikimedia else ()))


class PromptScriptText(StrictModel):
    text: str = Field(min_length=1, max_length=40_000)


@app.post("/api/prompt-script")
def read_prompt_script(request: PromptScriptText):
    return prompt_script.parse(request.text).public()


class PreviewAudio(StrictModel):
    video: VideoRequest
    reviewed: ReviewedStoryboard
    voice: Voice
    music: Music
    sound_effects: bool
    edit: AudioEdit
    recording_id: RecordingId | None = None


@app.post(video_route + "/audio-preview")
def preview_audio(project_id: UUID, video_id: UUID, request: PreviewAudio):
    with workspace.lock:
        folder = workspace.video(project_id, video_id)
        recording = workspace.recording(folder, request.recording_id) if request.recording_id else None
    if recording is None and request.voice != "none" and not voice_options()[request.voice]:
        raise HTTPException(503, "The selected narrator is unavailable. Choose another voice in Audio.")
    if not render_slot.acquire(blocking=False):
        raise HTTPException(409, "The studio is preparing audio or exporting a video. Try again once it finishes.")
    try:
        request.reviewed.for_request(request.video)
        plan, waveform = render_audio_preview(
            request.video, request.reviewed, recording, request.voice, request.music, request.sound_effects, request.edit,
        )
        return {"plan": plan, "audio": base64.b64encode(waveform).decode("ascii")}
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(422, str(exc)) from exc
    finally:
        render_slot.release()


@app.get("/api/directions")
def list_directions():
    return {"cards": directions.listing()}


class GenerateRequest(StrictModel):
    subject: str = Field(min_length=3, max_length=400)
    aspect: str = Field(default="16:9", pattern=r"^(?:16:9|9:16)$")
    style: str = Field(default="cinematic", max_length=30)
    mood: str = Field(default="", max_length=120)
    avoid: str = Field(default="", max_length=200)
    engine: str = Field(default="auto", pattern=r"^(?:auto|cloudflare|local)$")
    private: bool = False
    seed: int | None = Field(default=None, ge=1, le=2_147_483_647)


@app.get("/api/generate/status")
def generator_status():
    return generate.status()


@app.post(video_route + "/generate", status_code=201)
def generate_scene_still(project_id: UUID, video_id: UUID, request: GenerateRequest):
    with workspace.lock:
        video = workspace.video(project_id, video_id)
    try:
        return generate.generate_still(video, request.subject, aspect=request.aspect, style=request.style, mood=request.mood,
                                       avoid=request.avoid, engine=request.engine, private=request.private,
                                       seed=request.seed).metadata()
    except assets.AssetError as exc:
        raise HTTPException(503, str(exc)) from exc


@app.get("/api/stock/providers")
def stock_provider_status():
    return {"providers": assets.available_providers(), "auto": list(assets.AUTO_PROVIDERS)}


@app.post("/api/stock/search")
def stock_search(request: StockQuery):
    hits, errors = assets.search_stock(request.queries, request.aspect, providers=stock_providers(request.include_wikimedia),
                                       commercial_only=request.commercial_only)
    return {"hits": [hit.public() for hit in hits], "errors": errors}


@app.post(video_route + "/stock/use", status_code=201)
def stock_use(project_id: UUID, video_id: UUID, pick: StockPick):
    with workspace.lock:
        video = workspace.video(project_id, video_id)
        try:
            hit = assets.StockHit(**{**pick.model_dump(), "download_urls": tuple(pick.download_urls), "notes": tuple(pick.notes)})
            return assets.download_hit(hit, video).metadata()
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc


@app.post(video_route + "/stock/fill")
def stock_fill(project_id: UUID, video_id: UUID, request: StockFill):
    with workspace.lock:
        video = workspace.video(project_id, video_id)
    assignments, errors = assets.fill_scenes(
        [scene.model_dump() for scene in request.scenes], video, request.aspect,
        providers=stock_providers(request.include_wikimedia), commercial_only=request.commercial_only)
    return {"assignments": assignments, "errors": errors}


@app.get("/api/imports/legacy")
def legacy_preview():
    return workspace.legacy_preview()


@app.post("/api/imports/legacy")
def import_legacy(request: LegacyImport):
    return workspace.import_legacy(request.ids)


def reveal_folder(folder: Path) -> dict:
    try:
        subprocess.Popen(["explorer.exe", str(folder)], close_fds=True)
    except OSError as exc:
        raise HTTPException(503, "File Explorer could not open the folder.") from exc
    return {"opened": True}


@app.post(video_route + "/open-folder")
def open_video_folder(project_id: UUID, video_id: UUID):
    return reveal_folder(workspace.video(project_id, video_id))


@app.post(video_route + "/renders/{job_id}/open-folder")
def open_render_folder(project_id: UUID, video_id: UUID, job_id: UUID):
    folder, _ = project_job_state(project_id, video_id, job_id)
    return reveal_folder(folder)


def run_job(
    folder: Path, request: VideoRequest, audio: Path | None, voice: Voice, music: Music,
    sound_effects: bool, edit: AudioEdit, reviewed: ReviewedStoryboard | None, *, remove_audio: bool,
) -> None:
    try:
        render(folder, request, audio, voice, music, sound_effects, edit, reviewed)
        update_job(folder, "complete", "Export ready")
    except Exception as exc:
        log.exception("Render %s failed", folder.name)
        update_job(folder, "failed", str(exc) or "Export failed. Check the studio terminal.")
    finally:
        try:
            if audio and remove_audio:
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
    project_id: UUID | None = Form(None), video_id: UUID | None = Form(None),
    recording_id: RecordingId | None = Form(None), provider_id: Annotated[ProviderId | None, Form()] = None,
    prompt_preset: Annotated[str | None, Form(max_length=60)] = None,
    caption_look: Annotated[CaptionLook, Form()] = "clean",
    private: Annotated[bool, Form()] = False,
    directives: Annotated[str | None, Form(max_length=600_000)] = None,
    direction: Annotated[str | None, Form(max_length=1_200)] = None,
):
    try:
        request = VideoRequest(script=script, aspect=aspect, resolution=resolution, planner=planner, style=style,
                               model_tier=model_tier, provider_id=provider_id, prompt_preset=prompt_preset, caption_look=caption_look,
                               private=private, directives=json.loads(directives) if directives is not None else None,
                               direction=direction)
        edit = AudioEdit.model_validate_json(audio_edit) if audio_edit is not None else AudioEdit()
        reviewed = ReviewedStoryboard.model_validate_json(reviewed_storyboard) if reviewed_storyboard is not None else None
        if reviewed:
            reviewed.for_request(request)
    except ValidationError as exc:
        raise HTTPException(422, exc.errors(include_context=False, include_input=False)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if bool(project_id) != bool(video_id):
        raise HTTPException(422, "Provide both the project and video for this export.")
    if recording_id and (project_id is None or narration):
        raise HTTPException(422, "Choose one recording from this video or upload one with the export.")
    has_narration = bool(narration or recording_id)
    if not has_narration and (edit.trim_start or edit.trim_end is not None):
        raise HTTPException(422, "Upload a recording before setting trim points.")
    missing = [tool for tool, ready in available_tools().items() if not ready]
    if missing:
        raise HTTPException(503, f"Export needs {', '.join(missing)}. See README.md for setup.")
    if not has_narration and voice != "none" and not voice_options()[voice]:
        raise HTTPException(503, f"{voice.capitalize()} narration is unavailable. Choose another voice or upload audio.")
    track = music_track(music)
    if track and not track.is_file():
        raise HTTPException(503, "The selected music track is missing.")
    if narration and narration.size is not None and narration.size > MAX_AUDIO_BYTES:
        raise HTTPException(413, "Narration must be 64 MiB or smaller.")
    # Publish the queued job under the same lock used when moving projects to Trash.
    with workspace.lock:
        video_folder = workspace.video(project_id, video_id) if project_id and video_id else None
        if reviewed and any(scene.image_id for scene in reviewed.scenes):
            available_images = scene_images(video_folder)
            if any(scene.image_id and scene.image_id not in available_images for scene in reviewed.scenes):
                raise HTTPException(422, "A scene image is unavailable. Choose a saved still from this video.")
        saved_recording = workspace.recording(video_folder, recording_id) if video_folder and recording_id else None
        if not render_slot.acquire(blocking=False):
            raise HTTPException(409, "An export is already running.")
        folder = (video_folder / "renders" if video_folder else JOBS) / uuid4().hex
        audio = folder / "narration.input" if narration else saved_recording
        try:
            folder.mkdir()
            if narration and audio:
                with audio.open("wb") as output:
                    for chunk in iter(lambda: narration.file.read(1024 * 1024), b""):
                        if output.tell() + len(chunk) > MAX_AUDIO_BYTES:
                            raise HTTPException(413, "Narration must be 64 MiB or smaller.")
                        output.write(chunk)
            if video_folder:
                write_json(folder / "settings.json", {
                    "created_at": now(), "request": request.model_dump(), "voice": voice, "music": music,
                    "sound_effects": sound_effects, "audio_edit": edit.model_dump(), "recording_id": recording_id,
                    "reviewed_storyboard": reviewed.model_dump() if reviewed else None,
                })
            update_job(folder, "queued", "Starting local export")
            background.add_task(run_job, folder, request, audio, voice, music, sound_effects, edit, reviewed,
                                remove_audio=bool(narration))
        except BaseException:
            try:
                if audio and narration:
                    audio.unlink(missing_ok=True)
            finally:
                render_slot.release()
            raise
    return {"id": folder.name, "state": "queued", "message": "Starting local export"}


def read_job(folder: Path, url: str) -> tuple[Path, dict]:
    try:
        data = json.loads((folder / "job.json").read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise HTTPException(404, "Export was not found.") from exc
    data.update(render_summary(folder, data))
    if data["state"] == "complete":
        data["files"] = {name: f"{url}/files/{name}" for name in sorted(OUTPUTS | {"settings.json"})
                         if (folder / name).is_file()}
        try:
            qc = json.loads((folder / "qc.json").read_text(encoding="utf-8"))
            if "scenes_reused" in qc:
                data["scenes"] = {"rendered": qc["scenes_rendered"], "reused": qc["scenes_reused"]}
        except (OSError, ValueError, KeyError):
            pass
    return folder, data


def job_state(job_id: UUID) -> tuple[Path, dict]:
    folder = JOBS / job_id.hex
    if not (folder / "job.json").is_file():
        if path := next(workspace.render_folders(job_id.hex), None):
            folder = path.parent
    return read_job(folder, f"/api/jobs/{job_id.hex}")


def project_job_state(project_id: UUID, video_id: UUID, job_id: UUID) -> tuple[Path, dict]:
    folder = workspace.render_folder(project_id, video_id, job_id)
    url = video_route.format(project_id=project_id.hex, video_id=video_id.hex) + f"/renders/{job_id.hex}"
    return read_job(folder, url)


@app.get("/api/jobs/{job_id}")
def get_job(job_id: UUID):
    return job_state(job_id)[1]


@app.get("/api/jobs/{job_id}/files/{name}")
def get_file(job_id: UUID, name: str):
    return job_file(*job_state(job_id), name)


@app.get(video_route + "/renders/{job_id}")
def get_project_job(project_id: UUID, video_id: UUID, job_id: UUID):
    return project_job_state(project_id, video_id, job_id)[1]


@app.patch(video_route + "/renders/{job_id}")
def rename_project_job(project_id: UUID, video_id: UUID, job_id: UUID, request: NamedItem):
    return workspace.rename_render(project_id, video_id, job_id, request.name)


@app.delete(video_route + "/renders/{job_id}")
def delete_project_job(project_id: UUID, video_id: UUID, job_id: UUID):
    return workspace.remove_render(project_id, video_id, job_id)


@app.get(video_route + "/renders/{job_id}/files/{name}")
def get_project_file(project_id: UUID, video_id: UUID, job_id: UUID, name: str):
    return job_file(*project_job_state(project_id, video_id, job_id), name)


def job_file(folder: Path, data: dict, name: str):
    if name not in data.get("files", {}):
        raise HTTPException(404, "Output was not found.")
    return FileResponse(folder / name, filename=name, content_disposition_type="inline")


@app.get("/", include_in_schema=False)
def index():
    if not (dist / "index.html").is_file():
        return JSONResponse({"detail": "Run npm run build to open the studio."}, status_code=503)
    return FileResponse(dist / "index.html")


app.mount("/assets", StaticFiles(directory=dist / "assets", check_dir=False), name="assets")
