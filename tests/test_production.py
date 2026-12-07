import unittest

from pydantic import ValidationError

from studio.audio_edit import AudioEdit, stretch_cues, target_tempo
from studio.director import SceneRevision, create_storyboard, regenerate_scene
from studio.frames import local_scene, scene_key
from studio.storyboard import ReviewedScene, ReviewedStoryboard, VideoRequest, Visual, make_storyboard


class ProductionTests(unittest.TestCase):
    def test_browser_form_newlines_preserve_script_structure(self):
        request = VideoRequest(script="First scene.\r\n\r\nSecond scene.")
        self.assertEqual(request.script, "First scene.\n\nSecond scene.")

    def test_reviewed_scene_visuals_are_reused_at_new_timings(self):
        request = VideoRequest(script="Read a book. Use a timer.", planner="ollama")
        draft = ReviewedStoryboard(scenes=[
            ReviewedScene(narration="Read a book.", visual=Visual(template="steps", motion="reveal", action="spotlight", prop="book")),
            ReviewedScene(narration="Use a timer.", visual=Visual(template="character_problem", motion="point", action="countdown", prop="clock")),
        ])
        plan = create_storyboard(request, reviewed=draft, audio_seconds=60)
        self.assertEqual(plan.planner, "rules")
        self.assertEqual(plan.duration_in_frames, 1440)
        self.assertEqual([scene.action for scene in plan.scenes], ["spotlight", "countdown"])
        with self.assertRaisesRegex(ValueError, "no longer match"):
            create_storyboard(VideoRequest(script="Read a book. Use a chart."), reviewed=draft)

    def test_clip_key_uses_relative_timing_and_visual_choices(self):
        plan = make_storyboard(VideoRequest(script="Open a book. Open a book."))
        first, second = plan.scenes
        # Compare an identical scene shifted on the timeline by a fixed amount.
        shifted = first.model_copy(update={
            "id": second.id, "start": 99, "end": first.end + 99,
            "captions": [cue.model_copy(update={"start": cue.start + 99, "end": cue.end + 99}) for cue in first.captions],
        })
        self.assertEqual(local_scene(shifted).start, 0)
        self.assertEqual(scene_key(first, plan, "version"), scene_key(shifted, plan, "version"))
        changed = shifted.model_copy(update={"prop": "clock"})
        self.assertNotEqual(scene_key(first, plan, "version"), scene_key(changed, plan, "version"))

    def test_offline_revision_changes_the_scene_without_changing_text(self):
        request = SceneRevision(
            narration="Use a timer.", current=Visual(template="character_problem", motion="enter", action="countdown", prop="clock"),
            planner="rules", style="stickman",
        )
        updated = regenerate_scene(request)
        self.assertEqual(updated.prop, "clock")
        self.assertNotEqual(updated, request.current)
        self.assertEqual(request.narration, "Use a timer.")

    def test_audio_mix_and_target_length_are_bounded(self):
        with self.assertRaises(ValidationError):
            AudioEdit(trim_start=4, trim_end=3)
        with self.assertRaises(ValidationError):
            AudioEdit(target_seconds=301)
        self.assertAlmostEqual(target_tempo(58, 60), 58 / 60)
        with self.assertRaisesRegex(ValueError, "closer"):
            target_tempo(30, 60)
        self.assertEqual(stretch_cues([24, 100, 120], 60), [12, 50, 60])
        self.assertEqual(stretch_cues([10, 11, 12], 4), [2, 3, 4])
