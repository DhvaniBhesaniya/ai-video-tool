import json
import logging
import re
import shutil
import unicodedata
from collections.abc import Iterable
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from subprocess import SubprocessError
from tempfile import TemporaryDirectory
from threading import RLock
from typing import Annotated, BinaryIO, Literal
from uuid import UUID, uuid4

from fastapi import HTTPException
from pydantic import Field, StringConstraints

from .audio import Music, Voice
from .audio_edit import AudioEdit
from .render import OUTPUTS, probe, write_json
from .storyboard import MAX_SCRIPT_CHARS, CaptionLook, ProviderId, SceneDirective, Storyboard, StrictModel, Style, script_groups

log = logging.getLogger(__name__)
MAX_AUDIO_BYTES = 64 * 1024 * 1024
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
RecordingId = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
DirectorChoice = Literal["rules", "fast", "quality", "auto", "auto-private"] | ProviderId


class NamedItem(StrictModel):
    name: Name


class Recording(StrictModel):
    id: RecordingId
    name: Annotated[str, Field(min_length=1, max_length=255)]


class DraftPlan(Storyboard):
    preview_director: DirectorChoice = Field(alias="previewDirector")
    edited: bool = False


class Draft(StrictModel):
    script: str = Field(default="", max_length=MAX_SCRIPT_CHARS)
    brief: str = Field(default="", max_length=8_000)
    aspect: Literal["16:9", "9:16"] = "16:9"
    resolution: Literal["720p", "1080p"] = "720p"
    style: Style = "stickman"
    caption_look: CaptionLook = Field(default="clean", alias="captionLook")
    prompt_preset: str | None = Field(default=None, alias="promptPreset", max_length=60)
    director: DirectorChoice | None = None
    directives: list[SceneDirective] | None = Field(default=None, max_length=2_000)
    directive_script: str | None = Field(default=None, alias="directiveScript", max_length=MAX_SCRIPT_CHARS)
    direction: str | None = Field(default=None, max_length=1_200)
    voice: Voice | None = None
    music: Music = "calm"
    sound_effects: bool = Field(default=True, alias="soundEffects")
    audio_edit: AudioEdit = Field(default_factory=lambda: AudioEdit(music_level=24), alias="audioEdit")
    plan: DraftPlan | None = None
    recording: Recording | None = None


class NewVideo(NamedItem):
    draft: Draft = Field(default_factory=lambda: Draft(style="cinematic"))


class DraftUpdate(StrictModel):
    revision: int = Field(ge=0)
    draft: Draft


class LegacyImport(StrictModel):
    ids: list[UUID] = Field(min_length=1, max_length=100)


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_json(path: Path) -> dict:
    item = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(item, dict):
        raise ValueError(f"Expected an object in {path.name}.")
    return item


def item_folder(name: str, item_id: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_name.lower()).strip("-")[:48].rstrip("-")
    return f"{slug or 'untitled'}--{item_id}"


def find_item(root: Path, item_id: UUID, manifest: str, label: str) -> Path:
    for folder in root.glob(f"*--{item_id.hex}"):
        if (folder / manifest).is_file():
            return folder
    raise HTTPException(404, f"{label} was not found.")


def list_items(root: Path, manifest: str) -> list[tuple[Path, dict]]:
    items = []
    for path in root.glob(f"*/{manifest}"):
        try:
            items.append((path.parent, read_json(path)))
        except (OSError, ValueError):
            log.warning("Could not read workspace item %s", path)
    return items


def save_draft_file(folder: Path, draft: Draft, revision: int) -> None:
    path = folder / "drafts" / "draft.json"
    path.parent.mkdir(exist_ok=True)
    write_json(path, {"revision": revision, "draft": draft.model_dump(mode="json", by_alias=True)})


def rename_item(path: Path, name: str) -> dict:
    metadata = read_json(path)
    metadata["name"] = name
    write_json(path, metadata)
    return metadata


def render_summary(folder: Path, state: dict) -> dict:
    try:
        qc = read_json(folder / "qc.json") if state["state"] == "complete" else {}
    except (OSError, ValueError):
        qc = {}
    try:
        settings = read_json(folder / "settings.json")
    except (OSError, ValueError):
        settings = {}
    try:
        name = read_json(folder / "render.json").get("name")
    except (OSError, ValueError):
        name = None
    return {
        "id": folder.name, "name": name, "state": state["state"], "message": state.get("message", ""),
        "created_at": settings.get("created_at"), "duration_seconds": qc.get("duration_seconds"),
        "width": qc.get("width"), "height": qc.get("height"),
    }


class Workspace:
    def __init__(self, root: Path, legacy_jobs: Path):
        self.root = root
        self.legacy_jobs = legacy_jobs
        self.lock = RLock()
        self.import_lock = RLock()

    def projects(self) -> list[dict]:
        return sorted((metadata for _, metadata in list_items(self.root, "project.json")),
                      key=lambda item: (item["name"].casefold(), item["id"]))

    def create_project(self, name: str, *, imported: bool = False) -> tuple[Path, dict]:
        metadata = {"version": 1, "id": uuid4().hex, "name": name, "created_at": now()}
        if imported:
            metadata["legacy_imports"] = True
        with self.lock:
            self.root.mkdir(parents=True, exist_ok=True)
            folder = self.root / item_folder(name, metadata["id"])
            with TemporaryDirectory(prefix="project-", dir=self.root) as temp:
                staged = Path(temp) / "project"
                staged.mkdir()
                (staged / "videos").mkdir()
                write_json(staged / "project.json", metadata)
                staged.rename(folder)
        return folder, metadata

    def project(self, project_id: UUID) -> Path:
        return find_item(self.root, project_id, "project.json", "Project")

    def rename_project(self, project_id: UUID, name: str) -> dict:
        with self.lock:
            return rename_item(self.project(project_id) / "project.json", name)

    def remove_project(self, project_id: UUID) -> dict:
        with self.import_lock, self.lock:
            folder = self.project(project_id)
            return self.move_to_trash(folder, folder.glob("videos/*/renders/*/job.json"))

    def video(self, project_id: UUID, video_id: UUID) -> Path:
        return find_item(self.project(project_id) / "videos", video_id, "video.json", "Video")

    def rename_video(self, project_id: UUID, video_id: UUID, name: str) -> dict:
        with self.lock:
            return rename_item(self.video(project_id, video_id) / "video.json", name)

    def remove_video(self, project_id: UUID, video_id: UUID) -> dict:
        with self.import_lock, self.lock:
            folder = self.video(project_id, video_id)
            return self.move_to_trash(folder, folder.glob("renders/*/job.json"))

    def render_folder(self, project_id: UUID, video_id: UUID, job_id: UUID) -> Path:
        folder = self.video(project_id, video_id) / "renders" / job_id.hex
        if not (folder / "job.json").is_file():
            raise HTTPException(404, "Export was not found.")
        return folder

    def rename_render(self, project_id: UUID, video_id: UUID, job_id: UUID, name: str) -> dict:
        with self.lock:
            folder = self.render_folder(project_id, video_id, job_id)
            write_json(folder / "render.json", {"name": name})
            return render_summary(folder, read_json(folder / "job.json"))

    def remove_render(self, project_id: UUID, video_id: UUID, job_id: UUID) -> dict:
        with self.lock:
            folder = self.render_folder(project_id, video_id, job_id)
            return self.move_to_trash(folder, (folder / "job.json",))

    def move_to_trash(self, folder: Path, jobs: Iterable[Path]) -> dict:
        studio_root = self.root.parent.resolve()
        relative = Path(self.root.name) / folder.relative_to(self.root)
        trash = studio_root / "trash"
        if folder.resolve() != studio_root / relative or trash.resolve() != trash:
            raise HTTPException(409, "The item or Trash points outside its expected workspace folder.")
        try:
            for job in jobs:
                if read_json(job)["state"] in {"queued", "running"}:
                    raise HTTPException(409, "Wait for the active export to finish before deleting this item.")
            entry = trash / uuid4().hex
            entry.mkdir(parents=True)
            try:
                write_json(entry / "origin.json", {"path": relative.as_posix(), "deleted_at": now()})
                folder.rename(entry / "item")
            except OSError:
                try:
                    (entry / "origin.json").unlink(missing_ok=True)
                    (entry / "origin.tmp").unlink(missing_ok=True)
                    entry.rmdir()
                except OSError:
                    log.warning("Could not clean up incomplete Trash entry %s", entry)
                raise
        except PermissionError as exc:
            raise HTTPException(409, "Close any open files in the item and try again.") from exc
        except (OSError, ValueError, KeyError) as exc:
            raise HTTPException(503, "The item could not be moved to the studio Trash.") from exc
        return {"trashed": True}

    def videos(self, project_id: UUID) -> list[dict]:
        items = list_items(self.project(project_id) / "videos", "video.json")
        return [self.video_summary(folder, metadata) for folder, metadata in
                sorted(items, key=lambda item: item[1]["created_at"], reverse=True)]

    def video_summary(self, folder: Path, metadata: dict) -> dict:
        renders = [render_summary(path, state) for path, state in list_items(folder / "renders", "job.json")]
        renders.sort(key=lambda job: (job["created_at"] or "", job["id"]), reverse=True)
        return {**metadata, "renders": renders, "status": renders[0]["state"] if renders else "draft"}

    def stage_video(self, folder: Path, name: str, draft: Draft, *, legacy_id: str | None = None) -> dict:
        metadata = {"version": 1, "id": uuid4().hex, "name": name, "created_at": now()}
        if legacy_id:
            metadata["legacy_job_id"] = legacy_id
        folder.mkdir()
        (folder / "renders").mkdir()
        save_draft_file(folder, draft, 0)
        write_json(folder / "video.json", metadata)
        return metadata

    def create_video(self, project_id: UUID, request: NewVideo) -> dict:
        if request.draft.recording:
            raise HTTPException(422, "Upload the recording after creating the video.")
        with self.lock:
            videos = self.project(project_id) / "videos"
            with TemporaryDirectory(prefix="video-", dir=videos) as temp:
                staged = Path(temp) / "video"
                metadata = self.stage_video(staged, request.name, request.draft)
                staged.rename(videos / item_folder(request.name, metadata["id"]))
        return metadata

    def load_video(self, project_id: UUID, video_id: UUID) -> dict:
        folder = self.video(project_id, video_id)
        return {"video": self.video_summary(folder, read_json(folder / "video.json")),
                **read_json(folder / "drafts" / "draft.json")}

    def update_draft(self, folder: Path, update: DraftUpdate) -> dict:
        with self.lock:
            saved = read_json(folder / "drafts" / "draft.json")
            if saved["revision"] != update.revision:
                raise HTTPException(409, "This draft changed in another tab. Reload to see the saved version.")
            if update.draft.recording:
                self.recording(folder, update.draft.recording.id)
            revision = update.revision + 1
            save_draft_file(folder, update.draft, revision)
            return {"revision": revision}

    def upload_recording(self, folder: Path, name: str, source: BinaryIO) -> Recording:
        assets = folder / "source" / "assets"
        assets.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix="upload-", dir=assets) as temp:
            staged = Path(temp) / "recording"
            checksum = sha256()
            with staged.open("wb") as output:
                for chunk in iter(lambda: source.read(1024 * 1024), b""):
                    if output.tell() + len(chunk) > MAX_AUDIO_BYTES:
                        raise HTTPException(413, "Narration must be 64 MiB or smaller.")
                    checksum.update(chunk)
                    output.write(chunk)
                if output.tell() == 0:
                    raise HTTPException(422, "The recording is empty.")
            recording_id = checksum.hexdigest()
            destination = assets / f"{recording_id}.input"
            with self.lock:
                if not destination.exists():
                    staged.rename(destination)
        filename = re.split(r"[/\\]", name)[-1].strip()[:255] or "Recording"
        return Recording(id=recording_id, name=filename)

    def recording(self, folder: Path, recording_id: str) -> Path:
        path = folder / "source" / "assets" / f"{recording_id}.input"
        if not path.is_file():
            raise HTTPException(404, "Recording was not found in this video.")
        return path

    def render_folders(self, job_id: str = "*"):
        return self.root.glob(f"*/videos/*/renders/{job_id}/job.json")

    def legacy_items(self) -> dict[str, tuple[Path, dict]]:
        items = {}
        for folder, state in list_items(self.legacy_jobs, "job.json"):
            if re.fullmatch(r"[0-9a-f]{32}", folder.name) and state.get("state") == "complete":
                items[folder.name] = (folder, state)
        return items

    def imported_ids(self) -> dict[str, dict]:
        imported = {}
        for project, _ in list_items(self.root, "project.json"):
            for _, video in list_items(project / "videos", "video.json"):
                if legacy_id := video.get("legacy_job_id"):
                    imported[legacy_id] = video
        return imported

    def legacy_preview(self) -> list[dict]:
        imported = self.imported_ids()
        return [
            {**render_summary(folder, state), "name": legacy_name(folder),
             "imported": job_id in imported, "available": (folder / "video.mp4").is_file()}
            for job_id, (folder, state) in self.legacy_items().items()
        ]

    def import_legacy(self, ids: list[UUID]) -> dict:
        with self.import_lock:
            imported = self.imported_ids()
            items = self.legacy_items()
            project = next(((path, meta) for path, meta in list_items(self.root, "project.json")
                            if meta.get("legacy_imports")), None)
            videos, errors = [], []
            for job_id in dict.fromkeys(item.hex for item in ids):
                if job_id in imported:
                    videos.append(imported[job_id])
                    continue
                if job_id not in items:
                    errors.append({"id": job_id, "message": "Completed legacy export was not found."})
                    continue
                folder, state = items[job_id]
                try:
                    verified = verify_legacy_video(folder / "video.mp4")
                    if project is None:
                        project = self.create_project("Imported Studio Videos", imported=True)
                    videos.append(self.import_video(project[0], folder, state, verified))
                except (OSError, RuntimeError, ValueError, SubprocessError) as exc:
                    log.warning("Legacy import %s failed: %s", job_id, exc)
                    errors.append({"id": job_id, "message": "Could not verify or copy this MP4. Check FFprobe and the studio log."})
            return {"project": project[1] if project else None, "videos": videos, "errors": errors}

    def import_video(self, project: Path, source: Path, state: dict, verified: dict) -> dict:
        name = legacy_name(source)
        draft = Draft()
        try:
            plan = Storyboard.model_validate(read_json(source / "storyboard.json"))
            director = plan.director_provider.id if plan.director_provider else "quality" if plan.planner == "ollama" else "auto" if plan.planner == "auto" else "rules"
            saved_plan = DraftPlan(**plan.model_dump(), previewDirector=director)
            resolution = "1080p" if min(plan.width, plan.height) == 1080 else "720p"
            draft = Draft(script=plan.script, style=plan.style, captionLook=plan.caption_look, promptPreset=plan.prompt_preset, aspect=plan.aspect, resolution=resolution,
                          director=director, plan=saved_plan)
        except (OSError, ValueError):
            pass
        videos = project / "videos"
        with TemporaryDirectory(prefix="import-", dir=videos) as temp:
            staged = Path(temp) / "video"
            metadata = self.stage_video(staged, name, draft, legacy_id=source.name)
            render_folder = staged / "renders" / source.name
            render_folder.mkdir()
            for file in OUTPUTS:
                if (original := source / file).is_file():
                    shutil.copyfile(original, render_folder / file)
            qc = render_folder / "qc.json"
            existing_qc = read_json(qc) if qc.is_file() else {}
            write_json(qc, {**existing_qc, **verified})
            write_json(render_folder / "settings.json", {"created_at": metadata["created_at"], "legacy_job_id": source.name})
            write_json(render_folder / "job.json", state)
            staged.rename(videos / item_folder(name, metadata["id"]))
        return metadata


def legacy_name(folder: Path) -> str:
    try:
        groups = script_groups(read_json(folder / "storyboard.json")["script"])
        if groups:
            return " ".join(groups[0])[:100].rstrip()
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        pass
    return f"Export {folder.name[:8]}"


def verify_legacy_video(path: Path) -> dict:
    if not path.is_file():
        raise ValueError("MP4 is missing.")
    info = probe(path)
    video = next((stream for stream in info.get("streams", []) if stream.get("codec_type") == "video"), {})
    duration = float(info.get("format", {}).get("duration", 0))
    width, height = video.get("width", 0), video.get("height", 0)
    is_mp4 = "mp4" in info.get("format", {}).get("format_name", "").split(",")
    if not is_mp4 or not (0 < duration < float("inf") and width > 0 and height > 0):
        raise ValueError("The file has no playable MP4 video stream.")
    return {"duration_seconds": duration, "width": width, "height": height}
