"""Browser integration checks using isolated storage and simulated media commands."""

import io
import json
import socket
import time
import unittest
import wave
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch
from uuid import uuid4

import uvicorn
from playwright.sync_api import expect, sync_playwright

from studio import app as studio_app
from studio import director, prompt_library
from studio.ai_providers import FAST_MODEL, QUALITY_MODEL, ProviderError, ProviderStore
from studio.audio import voice_options
from studio.frames import ORIGIN, chromium_path, serve_bundle
from studio.projects import Workspace
from studio.render import update_job, write_json
from studio.storyboard import VideoRequest, make_storyboard
from test_ai_providers import fixture_protection, simulated_chat
from test_prompt_library import SOURCE_TEXT, reference_fixture


def tiny_wav():
    result = io.BytesIO()
    with wave.open(result, "wb") as samples:
        samples.setparams((1, 2, 8_000, 0, "NONE", "not compressed"))
        samples.writeframes(b"\0\0" * 800)
    return result.getvalue()


class WorkspaceBrowserTest(unittest.TestCase):
    def test_animated_narration_fits_both_formats(self):
        script = "But Bob deserves a little happiness, right?"
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=chromium_path())
            for aspect, style in (("16:9", "stickman"), ("9:16", "whiteboard")):
                with self.subTest(aspect=aspect):
                    plan = make_storyboard(VideoRequest(script=script, aspect=aspect, style=style, resolution="1080p"))
                    page = browser.new_page(viewport={"width": plan.width, "height": plan.height})
                    page.route("**/*", lambda route: serve_bundle(route, {}))
                    page.goto(f"{ORIGIN}/render.html")
                    page.wait_for_function("typeof window.drawFrame === 'function'")
                    safe = page.evaluate("""plan => {
                      window.setStoryboard(plan);
                      return Array.from({length: plan.duration_in_frames}, (_, frame) => window.drawFrame(frame)).every(Boolean);
                    }""", plan.model_dump(mode="json"))
                    self.assertTrue(safe, "Animated words should stay within the export's safe area.")
                    page.close()
            browser.close()

    def test_workspace_and_editor(self):
        self.assertTrue((studio_app.dist / "index.html").is_file(), "Build the frontend with npm run build first.")
        with TemporaryDirectory() as temporary, socket.socket() as listener:
            root = Path(temporary)
            workspace = Workspace(root / "projects", root / "jobs")
            provider_store = ProviderStore(root / "ai-providers.json")
            references = root / "videos.json"
            reference_fixture(references)
            legacy = root / "jobs" / uuid4().hex
            legacy.mkdir(parents=True)
            (legacy / "video.mp4").write_bytes(b"Fixture MP4 for file routing")
            update_job(legacy, "complete", "Legacy export ready")
            write_json(legacy / "qc.json", {"duration_seconds": 12, "width": 1280, "height": 720})

            def simulated_render(folder, request, audio, _voice, _music, _effects, edit, reviewed):
                if request.script.startswith("Trigger simulated failure"):
                    raise RuntimeError("Simulated encoder failure")
                if audio and audio.read_bytes() != tiny_wav():
                    raise ValueError("The uploaded recording changed.")
                plan = make_storyboard(request, visuals=reviewed.for_script(request.script) if reviewed else None)
                update_job(folder, "running", "Rendering animation")
                time.sleep(.2)
                (folder / "video.mp4").write_bytes(b"Fixture MP4 for file routing")
                write_json(folder / "qc.json", {"duration_seconds": edit.target_seconds or 12,
                                              "width": plan.width, "height": plan.height})

            def simulated_provider(url, timeout, payload=None, key=None):
                if ":11437/" in url:
                    raise ProviderError("The service could not be reached. Check the URL and whether the service is running.")
                if url.endswith("/models") and key == "fixture-key":
                    return {"data": [{"id": "fixture"}]}
                if payload and "creative_brief" in json.loads(payload["messages"][-1]["content"]):
                    return {"message": {"content": '{"script":"A cinematic draft about a night train.","style":"cinematic"}'}, "model": QUALITY_MODEL}
                return simulated_chat(url, timeout, payload, key)

            with patch.object(studio_app, "workspace", workspace), patch.object(studio_app, "JOBS", workspace.legacy_jobs), \
                    patch.object(director, "provider_store", provider_store), \
                    patch.object(prompt_library, "REFERENCE_FILE", references), \
                    patch("studio.ai_providers.dpapi", side_effect=fixture_protection), \
                    patch("studio.ai_providers.request_json", side_effect=simulated_provider), \
                    patch.object(studio_app, "available_tools", return_value={"simulated encoder": True}), \
                    patch.object(studio_app, "director_options", return_value={"ready": False, "quality": None, "fast": None}), \
                    patch.object(studio_app, "voice_options", return_value={key: False for key in voice_options()}), \
                    patch.object(studio_app, "render", side_effect=simulated_render), \
                    patch.object(studio_app, "reveal_folder", side_effect=lambda path: {"opened": path.is_dir()}) as revealed, \
                    patch("studio.projects.verify_legacy_video", return_value={"duration_seconds": 12, "width": 1280, "height": 720}):
                listener.bind(("127.0.0.1", 0))
                base = f"http://127.0.0.1:{listener.getsockname()[1]}"
                server = uvicorn.Server(uvicorn.Config(studio_app.app, log_level="critical"))
                thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
                thread.start()
                try:
                    for _ in range(100):
                        if server.started:
                            break
                        time.sleep(.05)
                    self.assertTrue(server.started, "The test server did not start.")
                    self.exercise_browser(base, revealed)
                finally:
                    server.should_exit = True
                    thread.join(timeout=10)

    def exercise_browser(self, base, revealed):
        with sync_playwright() as playwright:
            browser_path = chromium_path()
            browser = playwright.chromium.launch(executable_path=str(browser_path) if browser_path else None)
            context = browser.new_context(base_url=base, viewport={"width": 1440, "height": 900})
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(base)
            expect(page.get_by_role("heading", name="Projects", exact=True)).to_be_visible()
            self.exercise_ai_settings(page, context)
            page.get_by_label("Project name", exact=True).fill("Horror Stories")
            page.get_by_role("button", name="Create project").click()
            page.get_by_text("Edit project", exact=True).click()
            page.get_by_label("New project name").fill("Horror After Dark")
            page.get_by_role("button", name="Save project name").click()
            expect(page.get_by_role("button", name="Horror After Dark")).to_be_visible()
            page.get_by_label("Video name", exact=True).fill("The Last Train")
            page.get_by_role("button", name="Add video").click()
            expect(page.get_by_role("heading", name="The Last Train")).to_be_visible()
            first_video = page.url
            page.get_by_text("Edit video", exact=True).click()
            page.get_by_label("New video name").fill("The Night Train")
            page.get_by_role("button", name="Save video name").click()
            expect(page.get_by_role("heading", name="The Night Train")).to_be_visible()
            page.get_by_text("Edit video", exact=True).click()
            expect(page.get_by_label("Director", exact=True)).to_have_value("auto")
            page.get_by_label("Director", exact=True).select_option("local-ollama")
            page.get_by_role("button", name="Use sample script").click()
            expect(page.get_by_role("textbox", name="Script")).not_to_be_empty()
            page.get_by_role("button", name="Creative brief", exact=True).click()
            page.get_by_label("Creative brief", exact=True).fill("A cinematic short about a night train.")
            page.get_by_role("button", name="Generate script").click()
            expect(page.get_by_role("textbox", name="Script")).to_have_value("A cinematic draft about a night train.")
            script = "The station clock stopped. Then a phone lit up. Completion went from 20% to 65%."
            page.get_by_role("textbox", name="Script").fill(script)
            page.get_by_role("tab", name="Visuals").click()
            for style in ("Whiteboard", "Motion Graphics", "Kinetic Typography", "Stickman"):
                page.get_by_label("Visual style").select_option(label=style)
                page.get_by_role("button", name="Update storyboard").click()
                expect(page.get_by_role("button", name="Update storyboard")).to_be_enabled()
                expect(page.get_by_role("slider", name="Preview position")).to_be_visible()
            expect(page.get_by_text(f"Directed by Local Ollama · {QUALITY_MODEL}", exact=True)).to_be_visible()
            page.get_by_role("tab", name="Script").click()
            page.get_by_label("Director", exact=True).select_option(label="Hosted fixture · Hosted")
            expect(page.get_by_text("AI requests send the current brief or script to Hosted fixture.")).to_be_visible()
            page.get_by_role("button", name="Update storyboard").click()
            expect(page.get_by_text("Directed by Hosted fixture · fixture-version", exact=True)).to_be_visible()
            page.get_by_label("Director", exact=True).select_option(label="Offline fixture · Local")
            page.get_by_role("button", name="Update storyboard").click()
            expect(page.get_by_text("Used offline rules.", exact=False)).to_be_visible()
            expect(page.get_by_label("Director", exact=True).locator("option:checked")).to_have_text("Offline fixture · Local")
            page.get_by_label("Director", exact=True).select_option("local-ollama")
            page.get_by_role("button", name="Update storyboard").click()
            expect(page.get_by_text(f"Directed by Local Ollama · {QUALITY_MODEL}", exact=True)).to_be_visible()
            page.get_by_role("button", name="Play silently", exact=True).click()
            expect(page.get_by_role("button", name="Pause", exact=True)).to_be_visible()
            page.get_by_role("button", name="Pause", exact=True).click()
            page.get_by_role("tab", name="Visuals").click()
            page.get_by_role("button", name="Regenerate scene").click()
            expect(page.get_by_role("button", name="Regenerate scene")).to_be_enabled()
            page.get_by_label("Main prop").select_option("plant")
            page.get_by_label("Scene image").select_option("blue-marble")
            expect(page.locator("[data-scene-image]")).to_be_visible()
            page.get_by_role("tab", name="Captions").click()
            page.get_by_role("button", name="Punch", exact=True).click()
            expect(page.locator('[data-caption-look="pop"]')).to_be_visible()
            self.assertTrue(page.evaluate("document.documentElement.scrollHeight <= innerHeight + 2"))
            page.get_by_role("tab", name="Audio").click()
            page.get_by_label("Use a recording").set_input_files({"name": "sample.wav", "mimeType": "audio/wav", "buffer": tiny_wav()})
            expect(page.get_by_text("sample.wav", exact=True)).to_be_visible()
            page.get_by_text("Audio mix and length", exact=True).click()
            page.get_by_label("Target length (seconds)").fill("60")
            page.get_by_label("Trim end (seconds)").fill("0.1")
            page.get_by_role("button", name="Export MP4").click()
            expect(page.get_by_text("Export ready", exact=True)).to_be_visible()
            expect(page.get_by_role("link", name="Render settings")).to_be_visible()
            settings = context.request.get(page.get_by_role("link", name="Render settings").get_attribute("href")).json()
            self.assertEqual(settings["audio_edit"]["trim_end"], .1)
            self.assertEqual(settings["reviewed_storyboard"]["scenes"][0]["visual"]["prop"], "plant")
            self.assertEqual(settings["reviewed_storyboard"]["director_provider"]["id"], "local-ollama")
            self.assertEqual(settings["request"]["caption_look"], "pop")
            self.assertEqual(settings["reviewed_storyboard"]["scenes"][0]["image_id"], "blue-marble")
            media = page.locator("video").get_attribute("src")
            self.assertRegex(media, r"^/api/projects/[0-9a-f]{32}/videos/[0-9a-f]{32}/renders/[0-9a-f]{32}/files/video\.mp4$")
            self.assertEqual(context.request.get(media).body(), b"Fixture MP4 for file routing")
            part = context.request.get(media, headers={"Range": "bytes=0-6"})
            self.assertEqual((part.status, part.body()), (206, b"Fixture"))
            page.get_by_role("button", name="Open render folder").click()
            expect(page.get_by_text("Draft saved", exact=True)).to_be_visible()

            page.set_viewport_size({"width": 390, "height": 844})
            page.get_by_role("tab", name="Visuals").click()
            page.get_by_label("Format").select_option("9:16")
            page.get_by_label("Resolution").select_option("1080p")
            page.get_by_role("button", name="Export MP4").click()
            expect(page.get_by_label("Export revision")).to_contain_text("1080 × 1920")
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
            self.assertTrue(page.evaluate("document.documentElement.scrollHeight <= innerHeight + 2"))
            page.get_by_label("Export revision").select_option(index=1)
            expect(page.get_by_role("link", name="Render settings")).to_be_visible()
            page.get_by_text("Edit render", exact=True).click()
            page.get_by_label("New render name").fill("Landscape revision")
            page.get_by_role("button", name="Save render name").click()
            expect(page.get_by_label("Export revision")).to_contain_text("Landscape revision")
            page.once("dialog", lambda dialog: dialog.dismiss())
            page.get_by_role("button", name="Delete render").click()
            expect(page.get_by_label("Export revision").locator("option")).to_have_count(2)
            page.once("dialog", lambda dialog: dialog.accept())
            page.get_by_role("button", name="Delete render").click()
            expect(page.get_by_label("Export revision").locator("option")).to_have_count(1)
            self.assertEqual(context.request.get(media).status, 404)
            expect(page.get_by_text("Draft saved", exact=True)).to_be_visible()
            page.reload()
            expect(page.get_by_role("textbox", name="Script")).to_have_value(script)
            page.get_by_role("tab", name="Visuals").click()
            expect(page.get_by_label("Main prop")).to_have_value("plant")
            expect(page.get_by_label("Format")).to_have_value("9:16")
            page.get_by_role("tab", name="Audio").click()
            expect(page.get_by_text("sample.wav", exact=True)).to_be_visible()

            page.get_by_role("button", name="Back to projects").click()
            expect(page.get_by_role("link", name="The Night Train")).to_be_visible()
            expect(page.get_by_role("link", name="Preview export")).to_be_visible()
            page.get_by_role("button", name="Open folder", exact=True).click()
            page.get_by_label("Project name", exact=True).fill("Science Explainers")
            page.get_by_role("button", name="Create project").click()
            expect(page.get_by_role("heading", name="Science Explainers", exact=True)).to_be_visible()
            expect(page.get_by_role("link", name="The Night Train")).to_have_count(0)
            page.get_by_label("Video name", exact=True).fill("Gravity")
            page.get_by_role("button", name="Add video").click()
            page.get_by_role("textbox", name="Script").fill("Trigger simulated failure.")
            page.get_by_role("button", name="Export MP4").click()
            expect(page.get_by_text("Simulated encoder failure", exact=True)).to_be_visible()
            page.get_by_role("button", name="Back to projects").click()
            expect(page.get_by_text("Failed", exact=True)).to_be_visible()
            page.evaluate("localStorage.setItem('studio-workspace-v1', JSON.stringify({script: 'An older draft.', director: 'rules'}))")
            page.reload()
            page.get_by_role("button", name="Import browser draft").click()
            expect(page.get_by_role("textbox", name="Script")).to_have_value("An older draft.")
            self.assertIsNone(page.evaluate("localStorage.getItem('studio-workspace-v1')"))
            page.get_by_text("Edit video", exact=True).click()
            page.once("dialog", lambda dialog: dialog.accept())
            page.get_by_role("button", name="Delete video").click()
            expect(page.get_by_role("link", name="Gravity")).to_be_visible()
            expect(page.get_by_role("link", name="Imported browser draft")).to_have_count(0)
            page.get_by_text("Edit project", exact=True).click()
            page.once("dialog", lambda dialog: dialog.accept())
            page.get_by_role("button", name="Delete project").click()
            expect(page.get_by_role("button", name="Science Explainers")).to_have_count(0)
            expect(page.get_by_role("link", name="The Night Train")).to_be_visible()

            page.get_by_role("button", name="Preview legacy imports").click()
            page.get_by_role("checkbox", name="Export", exact=False).check()
            page.get_by_role("button", name="Import selected").click()
            expect(page.get_by_role("button", name="Imported Studio Videos")).to_be_visible()
            expect(page.get_by_role("button", name="Import selected")).to_be_disabled()
            expect(page.get_by_role("link", name="Preview export")).to_be_visible()

            page.goto(first_video)
            page.get_by_role("tab", name="Audio").click()
            page.get_by_role("button", name="Remove recording").click()
            expect(page.get_by_text("Draft saved", exact=True)).to_be_visible()
            page.reload()
            expect(page.get_by_role("textbox", name="Script")).to_have_value(script)
            page.get_by_role("tab", name="Audio").click()
            expect(page.get_by_text("sample.wav", exact=True)).to_have_count(0)
            self.exercise_prompt_library(page, context, script)
            page.get_by_role("button", name="AI settings").click()
            page.get_by_role("button", name="Hosted fixture Hosted · Enabled").click()
            page.once("dialog", lambda dialog: dialog.accept())
            page.get_by_role("button", name="Delete provider").click()
            expect(page.get_by_role("button", name="Hosted fixture Hosted · Enabled")).to_have_count(0)
            expect(page.get_by_role("button", name="Local Ollama Local · Default")).to_be_visible()
            self.assertEqual(revealed.call_count, 2)
            self.assertEqual(errors, [])
            browser.close()

    def exercise_prompt_library(self, page, context, script):
        origin = page.url.split("/", 3)[:3]
        external_requests = []

        def record_external(request):
            if request.url.startswith(("http:", "https:")) and request.url.split("/", 3)[:3] != origin:
                external_requests.append(request.url)

        page.on("request", record_external)
        page.get_by_role("tab", name="Visuals").click()
        page.get_by_text("Prompt library", exact=True).click()
        page.get_by_role("button", name="Source prompts").click()
        page.get_by_label("Source category").select_option("interactive")
        page.get_by_role("button", name="Next page").click()
        expect(page.get_by_text("13–13 of 13 source prompts", exact=True)).to_be_visible()
        page.get_by_label("Source category").select_option("explainer")
        page.get_by_label("Search source prompts").fill("gears")
        page.get_by_role("button", name="Read prompt Gear train").click()
        expect(page.get_by_label("Source prompt text").locator("pre")).to_have_text(SOURCE_TEXT)
        self.assertFalse(page.evaluate("Boolean(window.promptFixtureRan)"))
        expect(page.get_by_role("region", name="Prompt library", exact=True).get_by_role("link")).to_have_count(0)
        self.assertEqual(external_requests, [])
        page.remove_listener("request", record_external)
        page.get_by_role("button", name="Close prompt").click()
        page.get_by_role("button", name="Studio presets").click()
        page.get_by_label("Preset category").select_option("Explainers")
        expect(page.get_by_role("button", name="Apply Story reveal")).to_have_count(0)
        page.get_by_role("button", name="Apply Guided walkthrough").click()
        expect(page.get_by_label("Visual style")).to_have_value("whiteboard")
        page.get_by_role("tab", name="Script").click()
        page.get_by_label("Director", exact=True).select_option("rules")
        page.get_by_role("button", name="Update storyboard").click()
        expect(page.get_by_role("button", name="Update storyboard")).to_be_enabled()
        expect(page.get_by_role("textbox", name="Script")).to_have_value(script)
        expect(page.get_by_text("Draft saved", exact=True)).to_be_visible()
        self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= innerWidth"))
        page.reload()
        page.get_by_role("tab", name="Visuals").click()
        expect(page.get_by_text("Selected preset · Guided walkthrough", exact=True)).to_be_visible()
        expect(page.get_by_label("Visual style")).to_have_value("whiteboard")
        page.get_by_role("tab", name="Exports").click()
        history = page.get_by_label("Export revision")
        previous = history.input_value()
        page.get_by_role("button", name="Export MP4").click()
        expect(history).not_to_have_value(previous)
        expect(page.get_by_text("Export ready", exact=True)).to_be_visible()
        link = page.get_by_role("link", name="Render settings").get_attribute("href")
        settings = context.request.get(link).json()
        self.assertEqual(settings["request"]["prompt_preset"], "guided-walkthrough")
        self.assertEqual(settings["reviewed_storyboard"]["prompt_preset"], "guided-walkthrough")
        page.get_by_role("tab", name="Visuals").click()
        page.get_by_role("button", name="Clear preset").click()
        expect(page.get_by_text("Selected preset · Guided walkthrough", exact=True)).to_have_count(0)

    def exercise_ai_settings(self, page, context):
        page.get_by_role("link", name="AI settings").click()
        expect(page.get_by_role("heading", name="AI Providers")).to_be_visible()
        expect(page.get_by_role("button", name="Local Ollama Local · Default")).to_be_visible()
        page.get_by_label("Server base URL").fill("http://127.0.0.1:11435")
        page.get_by_role("button", name="Refresh models").click()
        expect(page.get_by_text("2 models available.", exact=False)).to_be_visible()
        page.get_by_label("Model", exact=True).fill(FAST_MODEL)
        page.get_by_role("button", name="Test Connection").click()
        expect(page.get_by_text(f"Responding model {FAST_MODEL}.", exact=False)).to_be_visible()
        page.get_by_label("Model", exact=True).fill(QUALITY_MODEL)
        page.get_by_role("button", name="Test Connection").click()
        expect(page.get_by_text(f"Responding model {QUALITY_MODEL}.", exact=False)).to_be_visible()
        page.get_by_role("button", name="Save provider").click()
        expect(page.get_by_text("Provider saved.", exact=True)).to_be_visible()

        page.get_by_role("button", name="Add provider").click()
        page.get_by_label("Provider name").fill("Offline fixture")
        page.get_by_label("Server base URL").fill("http://127.0.0.1:11437")
        page.get_by_label("Model", exact=True).fill(FAST_MODEL)
        page.get_by_role("button", name="Test Connection").click()
        expect(page.get_by_role("alert")).to_contain_text("could not be reached")
        page.get_by_role("button", name="Save provider").click()
        expect(page.get_by_role("button", name="Offline fixture Local · Enabled")).to_be_visible()

        page.get_by_role("button", name="Add provider").click()
        page.get_by_label("Provider name").fill("Hosted fixture")
        page.get_by_label("Connection type").select_option(label="Hosted OpenAI-compatible")
        page.get_by_label("Server base URL").fill("https://provider.example/v1")
        page.get_by_label("Model", exact=True).fill("fixture")
        page.get_by_label("API key").fill("wrong-key")
        page.get_by_role("button", name="Test Connection").click()
        expect(page.get_by_role("alert")).to_contain_text("Authentication failed")
        page.get_by_label("API key").fill("fixture-key")
        page.get_by_role("button", name="Test Connection").click()
        expect(page.get_by_text("Responding model fixture-version.", exact=False)).to_be_visible()
        page.get_by_role("button", name="Save provider").click()
        expect(page.get_by_role("button", name="Hosted fixture Hosted · Enabled")).to_be_visible()
        expect(page.get_by_label("API key")).to_have_value("")
        self.assertNotIn("fixture-key", json.dumps(context.request.get("/api/ai/providers").json()))
        self.assertEqual(context.request.post("/api/ai/default", data={"id": "rules"},
                                             headers={"Origin": "https://other.example"}).status, 403)
        page.reload()
        expect(page.get_by_label("Server base URL")).to_have_value("http://127.0.0.1:11435")
        page.get_by_role("link", name="Back to projects").click()


if __name__ == "__main__":
    unittest.main()
