import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pydantic import ValidationError

from studio import director, prompt_library
from studio.ai_providers import BASE, FAST_MODEL, LOCAL_ID, ProviderSave, ProviderStore
from studio.storyboard import ReviewedScene, ReviewedStoryboard, VideoRequest, Visual, make_storyboard


SOURCE_TEXT = '<script>window.promptFixtureRan = true</script> An example about gears.'


def reference_fixture(path):
    entries = [
        {"slug": "gear-demo", "title": "Gear train", "author": "demo", "category": "explainer",
         "tech_tags": ["svg"], "prompt_partial": False, "post_url": "https://x.com/demo/status/123",
         "poster_url": "https://example.com/poster.png", "prompt": SOURCE_TEXT},
        {"slug": "grid-demo", "title": "A grid in motion", "author": "sample", "category": "motion",
         "prompt_partial": True, "post_url": "javascript:example()", "prompt": "An original post about a grid."},
    ]
    entries.extend({"slug": f"demo-{index}", "author": "sample", "category": "interactive", "prompt": "A game idea."}
                   for index in range(13))
    path.write_text(json.dumps(entries), encoding="utf-8")


class PromptLibraryTests(unittest.TestCase):
    def test_project_catalogue_matches_its_index_file(self):
        rows = json.loads(prompt_library.REFERENCE_FILE.read_text(encoding="utf-8"))
        data = prompt_library.search_references(None, "", 0)
        self.assertTrue(data["available"])
        self.assertEqual(data["total"], len(rows))
        self.assertTrue(prompt_library.get_reference(rows[0]["slug"])["prompt"].strip())

    def test_local_index_filters_paginates_and_keeps_raw_text_on_its_own_endpoint(self):
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / "videos.json"
            with patch.object(prompt_library, "REFERENCE_FILE", path):
                self.assertFalse(prompt_library.search_references(None, "", 0)["available"])
                reference_fixture(path)
                match = prompt_library.search_references("explainer", "svg gears", 0)
                self.assertEqual([item["slug"] for item in match["items"]], ["gear-demo"])
                self.assertEqual(set(match["items"][0]), {"slug", "title", "author", "category", "tags", "partial"})
                detail = prompt_library.get_reference("gear-demo")
                self.assertEqual(detail, {**match["items"][0], "prompt": SOURCE_TEXT})
                self.assertIsNone(prompt_library.get_reference("../settings"))
                self.assertTrue(prompt_library.get_reference("grid-demo")["partial"])
                first = prompt_library.search_references("interactive", "", 0)
                second = prompt_library.search_references("interactive", "", first["next_offset"])
                self.assertEqual((len(first["items"]), len(second["items"])), (12, 1))
                self.assertEqual(second["previous_offset"], 0)
                self.assertIsNone(second["next_offset"])
                path.write_text("{}", encoding="utf-8")
                self.assertFalse(prompt_library.search_references(None, "", 0)["available"])

    def test_registered_presets_apply_without_ollama_and_preserve_narration_and_timing(self):
        script = "The quiet opening holds. Then scroll on your phone. What happens now?"
        for preset in prompt_library.PRESETS.values():
            for aspect in ("16:9", "9:16"):
                with self.subTest(preset=preset.id, aspect=aspect):
                    request = VideoRequest(script=script, style=preset.style, aspect=aspect, prompt_preset=preset.id)
                    plan = director.create_storyboard(request)
                    baseline = make_storyboard(VideoRequest(script=script, style=preset.style, aspect=aspect))
                    self.assertEqual(plan.prompt_preset, preset.id)
                    self.assertEqual((plan.planner, plan.scenes[0].motion), ("rules", preset.motion))
                    self.assertEqual(plan.scenes[1:], baseline.scenes[1:])
                    self.assertEqual(plan.script, baseline.script)
                    self.assertEqual(plan.scenes[0].captions, baseline.scenes[0].captions)
                    self.assertEqual(plan.duration_in_frames, baseline.duration_in_frames)

    def test_explicit_cues_change_layout_without_inventing_comparison_values(self):
        contrasted = director.create_storyboard(VideoRequest(script="The view is muted before and bright after.",
            style="motion_graphics", prompt_preset="before-and-after"))
        self.assertEqual(contrasted.scenes[0].action, "compare")
        self.assertIsNone(contrasted.scenes[0].metric)
        measured = director.create_storyboard(VideoRequest(script="Completion went from 20% to 65%.",
            style="motion_graphics", prompt_preset="before-and-after"))
        self.assertEqual((measured.scenes[0].metric.start, measured.scenes[0].metric.end), (20, 65))
        causal = director.create_storyboard(VideoRequest(script="A tiny change triggers a large effect.",
            style="whiteboard", prompt_preset="cause-and-effect"))
        self.assertEqual(causal.scenes[0].action, "connect")

    def test_preset_matches_reviewed_export_and_rejects_source_ids(self):
        with self.assertRaises(ValidationError):
            VideoRequest(script="A sample.", prompt_preset="gear-demo")
        with self.assertRaises(ValidationError):
            VideoRequest(script="A sample.", style="stickman", prompt_preset="guided-walkthrough")
        request = VideoRequest(script="A sample.", style="whiteboard", prompt_preset="guided-walkthrough")
        reviewed = ReviewedStoryboard(prompt_preset=request.prompt_preset, scenes=[
            ReviewedScene(narration="A sample.", visual=Visual(template="comparison", motion="enter")),
        ])
        exported = director.create_storyboard(request, reviewed=reviewed, target_seconds=60)
        self.assertEqual((exported.prompt_preset, exported.scenes[0].template), (request.prompt_preset, "comparison"))
        with self.assertRaisesRegex(ValueError, "preset changed"):
            director.create_storyboard(request.model_copy(update={"prompt_preset": None}), reviewed=reviewed)

    def test_provider_receives_only_selected_guidance_and_caches_presets_separately(self):
        with TemporaryDirectory() as temporary:
            path = Path(temporary)
            index = path / "videos.json"
            reference_fixture(index)
            store = ProviderStore(path / "providers.json")
            store.save(LOCAL_ID, ProviderSave(name="Local", base_url=BASE, model=FAST_MODEL))
            director.choose_provider_visuals.cache_clear()
            self.addCleanup(director.choose_provider_visuals.cache_clear)
            with patch.object(director, "provider_store", store), patch.object(prompt_library, "REFERENCE_FILE", index), \
                    patch("studio.ai_providers.request_json", return_value={
                        "message": {"content": '{"scenes":[{"template":"steps","motion":"reveal"}]}'}, "model": FAST_MODEL,
                    }) as provider:
                script = "A single scene."
                for preset_id in ("guided-walkthrough", "cause-and-effect"):
                    request = VideoRequest(script=script, style="whiteboard", planner="provider", provider_id=LOCAL_ID,
                                           prompt_preset=preset_id)
                    first = director.create_storyboard(request)
                    self.assertEqual(director.create_storyboard(request), first)
                    self.assertEqual(first.prompt_preset, preset_id)
                    messages = provider.call_args.args[2]["messages"]
                    self.assertIn(prompt_library.PRESETS[preset_id].guidance, messages[0]["content"])
                    self.assertNotIn("promptFixtureRan", json.dumps(messages))
                    self.assertEqual(json.loads(messages[1]["content"])["narration_lines"], [script])
                self.assertEqual(provider.call_count, 2)


if __name__ == "__main__":
    unittest.main()
