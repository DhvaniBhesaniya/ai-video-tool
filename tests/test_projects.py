import asyncio
import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import UUID, uuid4

from fastapi import BackgroundTasks, HTTPException

from studio import app as studio_app
from studio.projects import Draft, DraftUpdate, NewVideo, Workspace, read_json
from studio.render import update_job, write_json
from studio.storyboard import VideoRequest, make_storyboard


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.workspace = Workspace(self.root / "projects", self.root / "jobs")
        self.workspace.legacy_jobs.mkdir()
        self.project_path, project = self.workspace.create_project("Horror Stories")
        self.project_id = UUID(project["id"])
        video = self.workspace.create_video(self.project_id, NewVideo(name="The Last Train"))
        self.video_id = UUID(video["id"])
        self.video_path = self.workspace.video(self.project_id, self.video_id)

    def test_project_ids_and_drafts_survive_rename_and_restart(self):
        _, other = self.workspace.create_project("Horror Stories")
        other_id = UUID(other["id"])
        second = self.workspace.create_video(other_id, NewVideo(name="The Last Train", draft=Draft(script="Second script.")))
        first = "First scene.\nसुरक्षित क्रम."
        saved = self.workspace.update_draft(self.video_path, DraftUpdate(revision=0, draft=Draft(script=first, aspect="9:16")))
        self.assertEqual(saved, {"revision": 1})
        renamed = self.workspace.rename_project(self.project_id, "Horror / Stories: After Dark")
        restarted = Workspace(self.workspace.root, self.workspace.legacy_jobs)
        self.assertEqual(self.project_path, restarted.project(self.project_id))
        self.assertEqual(renamed["id"], self.project_id.hex)
        self.assertEqual(restarted.load_video(self.project_id, self.video_id)["draft"]["script"], first)
        self.assertEqual(restarted.load_video(other_id, UUID(second["id"]))["draft"]["script"], "Second script.")
        with self.assertRaises(HTTPException) as error:
            restarted.load_video(other_id, self.video_id)
        self.assertEqual(error.exception.status_code, 404)

    def test_stale_save_is_rejected_and_rendered_recording_is_preserved(self):
        recording = self.workspace.upload_recording(self.video_path, r"C:\source\line.wav", io.BytesIO(b"audio data"))
        again = self.workspace.upload_recording(self.video_path, "same.wav", io.BytesIO(b"audio data"))
        self.assertEqual(recording.id, again.id)
        self.assertEqual(recording.name, "line.wav")
        draft = Draft(script="Some words.", recording=recording)
        self.workspace.update_draft(self.video_path, DraftUpdate(revision=0, draft=draft))
        with self.assertRaises(HTTPException) as error:
            self.workspace.update_draft(self.video_path, DraftUpdate(revision=0, draft=Draft(script="Lost update.")))
        self.assertEqual(error.exception.status_code, 409)
        self.assertEqual(self.workspace.load_video(self.project_id, self.video_id)["draft"]["recording"], recording.model_dump())

        def fake_render(folder, request, audio, *_args):
            self.assertEqual(audio.read_bytes(), b"audio data")
            self.assertEqual(request.script, "Some words.")
            write_json(folder / "qc.json", {"duration_seconds": 60, "width": 1280, "height": 720})
            (folder / "video.mp4").write_bytes(b"sample")

        with patch.object(studio_app, "workspace", self.workspace), patch.object(studio_app, "available_tools", return_value={}), \
                patch.object(studio_app, "render", side_effect=fake_render):
            background = BackgroundTasks()
            job = studio_app.start_job(background, "Some words.", "16:9", "720p", "rules", "stickman", "quality",
                                       "none", "none", False, None, None, None,
                                       self.project_id, self.video_id, recording.id)
            key = UUID(job["id"])
            self.assertEqual(studio_app.get_project_job(self.project_id, self.video_id, key)["state"], "queued")
            with self.assertRaises(HTTPException) as active:
                studio_app.delete_project(self.project_id)
            self.assertEqual(active.exception.status_code, 409)
            asyncio.run(background())
            result = studio_app.get_project_job(self.project_id, self.video_id, key)
            self.assertEqual(result["state"], "complete")
            self.assertEqual(result["duration_seconds"], 60)
            self.assertIn("settings.json", result["files"])
            output = self.video_path / "renders" / key.hex
            settings = read_json(output / "settings.json")
            self.assertEqual(settings["recording_id"], recording.id)
            self.assertEqual(studio_app.get_job(key)["state"], "complete")
            with self.assertRaises(HTTPException):
                studio_app.get_project_file(self.project_id, self.video_id, key, "job.json")
        self.assertEqual(self.workspace.recording(self.video_path, recording.id).read_bytes(), b"audio data")

    def test_failed_or_interrupted_jobs_remain_in_video_history(self):
        failed = self.video_path / "renders" / uuid4().hex
        failed.mkdir()
        update_job(failed, "running", "Rendering")

        async def restart():
            async with studio_app.lifespan(studio_app.app):
                return self.workspace.load_video(self.project_id, self.video_id)["video"]

        with patch.object(studio_app, "workspace", self.workspace), patch.object(studio_app, "JOBS", self.workspace.legacy_jobs):
            recovered = asyncio.run(restart())
        self.assertEqual(recovered["status"], "failed")
        self.assertIn("restarted", recovered["renders"][0]["message"])

    def test_render_rename_and_trash_keep_original_files_and_other_renders(self):
        first_id, second_id = uuid4(), uuid4()
        for job_id in (first_id, second_id):
            folder = self.video_path / "renders" / job_id.hex
            folder.mkdir()
            update_job(folder, "complete", "Export ready")
            write_json(folder / "settings.json", {"settings": "immutable"})
            (folder / "video.mp4").write_bytes(b"export fixture")

        renamed = self.workspace.rename_render(self.project_id, self.video_id, first_id, "Landscape revision")
        self.assertEqual(renamed["name"], "Landscape revision")
        self.workspace.remove_render(self.project_id, self.video_id, first_id)
        remaining = self.workspace.load_video(self.project_id, self.video_id)["video"]["renders"]
        self.assertEqual([item["id"] for item in remaining], [second_id.hex])
        entry = next((self.root / "trash").iterdir())
        self.assertEqual(read_json(entry / "origin.json")["path"],
                         (self.video_path / "renders" / first_id.hex).relative_to(self.root).as_posix())
        self.assertEqual(read_json(entry / "item" / "settings.json"), {"settings": "immutable"})
        self.assertEqual((entry / "item" / "video.mp4").read_bytes(), b"export fixture")

    def test_active_renders_block_trash_at_every_level(self):
        job_id = uuid4()
        folder = self.video_path / "renders" / job_id.hex
        folder.mkdir()
        remove_actions = [lambda: self.workspace.remove_render(self.project_id, self.video_id, job_id),
                          lambda: self.workspace.remove_video(self.project_id, self.video_id),
                          lambda: self.workspace.remove_project(self.project_id)]
        for state in ("queued", "running"):
            update_job(folder, state, "Still working")
            for action in remove_actions:
                with self.assertRaises(HTTPException) as error:
                    action()
                self.assertEqual(error.exception.status_code, 409)
        self.assertTrue(folder.is_dir())
        self.assertFalse((self.root / "trash").exists())

    def test_busy_folder_keeps_the_original_and_cleans_incomplete_trash_entry(self):
        with patch.object(Path, "rename", side_effect=PermissionError("File is open")):
            with self.assertRaises(HTTPException) as error:
                self.workspace.remove_video(self.project_id, self.video_id)
        self.assertEqual(error.exception.status_code, 409)
        self.assertTrue((self.video_path / "video.json").is_file())
        self.assertEqual(list((self.root / "trash").iterdir()), [])

    def test_video_and_project_moves_are_scoped_and_keep_stable_ids_until_deleted(self):
        renamed = self.workspace.rename_video(self.project_id, self.video_id, "The Night Train")
        self.assertEqual(renamed["id"], self.video_id.hex)
        self.assertEqual(self.workspace.video(self.project_id, self.video_id), self.video_path)
        _, other = self.workspace.create_project("Unrelated project")
        other_id = UUID(other["id"])
        with self.assertRaises(HTTPException) as wrong_project:
            self.workspace.remove_video(other_id, self.video_id)
        self.assertEqual(wrong_project.exception.status_code, 404)

        self.workspace.remove_video(self.project_id, self.video_id)
        self.assertEqual(self.workspace.videos(self.project_id), [])
        self.workspace.create_video(self.project_id, NewVideo(name="Another video"))
        self.workspace.remove_project(self.project_id)
        reopened = Workspace(self.workspace.root, self.workspace.legacy_jobs)
        self.assertEqual([item["id"] for item in reopened.projects()], [other_id.hex])
        trash = self.root / "trash"
        self.assertEqual(len(list(trash.glob("*/origin.json"))), 2)
        self.assertTrue(any(trash.glob("*/item/drafts/draft.json")))
        self.assertTrue(any(trash.glob("*/item/videos/*/video.json")))

    def test_legacy_import_retains_original_links_and_can_be_retried(self):
        legacy_id, corrupt_id = uuid4(), uuid4()
        for job_id in (legacy_id, corrupt_id):
            folder = self.workspace.legacy_jobs / job_id.hex
            folder.mkdir()
            update_job(folder, "complete", "Export ready")
            (folder / "video.mp4").write_bytes(b"original")
            plan = make_storyboard(VideoRequest(script="The lights go out. Then the station clock stops."))
            write_json(folder / "storyboard.json", plan.model_dump())
        info = {"streams": [{"codec_type": "video", "width": 1280, "height": 720}],
                "format": {"duration": "12.5", "format_name": "mov,mp4"}}

        def fake_probe(path):
            return info if path.parent.name == legacy_id.hex else {"streams": [], "format": {}}

        with patch("studio.projects.probe", side_effect=fake_probe) as probe:
            self.assertFalse(any(job["imported"] for job in self.workspace.legacy_preview()))
            probe.assert_not_called()
            result = self.workspace.import_legacy([legacy_id, legacy_id, corrupt_id])
            repeated = self.workspace.import_legacy([legacy_id])
            self.assertEqual(probe.call_count, 2)
        self.assertEqual([item["id"] for item in result["errors"]], [corrupt_id.hex])
        self.assertEqual(len(result["videos"]), 1)
        self.assertEqual(repeated["videos"], result["videos"])
        project = UUID(result["project"]["id"])
        imported = UUID(result["videos"][0]["id"])
        video = self.workspace.load_video(project, imported)
        self.assertEqual(video["video"]["status"], "complete")
        self.assertEqual(video["video"]["renders"][0]["duration_seconds"], 12.5)
        self.assertEqual(video["draft"]["script"], plan.script)
        with patch.object(studio_app, "workspace", self.workspace), patch.object(studio_app, "JOBS", self.workspace.legacy_jobs):
            legacy = studio_app.get_file(legacy_id, "video.mp4")
            copied = studio_app.get_project_file(project, imported, legacy_id, "video.mp4")
        self.assertNotEqual(legacy.path, copied.path)
        self.assertEqual(Path(legacy.path).read_bytes(), Path(copied.path).read_bytes())
        self.workspace.remove_project(project)
        self.assertTrue(Path(legacy.path).is_file())
        self.assertFalse(next(item for item in self.workspace.legacy_preview() if item["id"] == legacy_id.hex)["imported"])


if __name__ == "__main__":
    unittest.main()
