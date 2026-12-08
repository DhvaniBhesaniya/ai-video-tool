import unittest
from unittest.mock import patch

from pydantic import ValidationError

from studio.director import FAST_MODEL, QUALITY_MODEL, create_storyboard, model_for, plan_batches
from studio.storyboard import ReviewedScene, ReviewedStoryboard, VideoRequest, Visual, comparison_metric, make_storyboard


class StoryboardTests(unittest.TestCase):
    def test_finance_story_grounds_visuals_and_reuses_them_at_export(self):
        script = (
            "Bob earns thirty thousand rupees a month. Then comes rent, electricity, groceries and transport. "
            "Just like that, twenty thousand disappears. Pay yourself first. "
            "Save three thousand on payday, spend twenty thousand on necessities, and enjoy the remaining seven thousand. "
            "Do that for twelve months, and Bob has thirty-six thousand saved."
        )
        request = VideoRequest(script=script, style="stickman")
        unrelated = Visual(template="comparison", motion="highlight", prop="cloud", secondary="target")
        plan = make_storyboard(request, visuals=[unrelated] * 6)
        self.assertEqual([scene.beat.kind for scene in plan.scenes], [
            "payday", "bills", "bills", "save_first", "budget_split", "savings_growth",
        ])
        self.assertEqual(plan.scenes[1].beat.items, ["Rent", "Electricity", "Groceries", "Transport"])
        self.assertEqual(plan.scenes[2].beat.amounts, [20000])
        self.assertEqual(plan.scenes[4].beat.amounts, [3000, 20000, 7000])
        self.assertEqual((plan.scenes[5].beat.months, plan.scenes[5].beat.amounts), (12, [36000]))
        self.assertTrue(all(scene.action == "story" and scene.prop == "default" for scene in plan.scenes))
        reviewed = ReviewedStoryboard(scenes=[
            ReviewedScene(narration=scene.narration, visual=Visual.model_validate(scene.model_dump(include=set(Visual.model_fields))))
            for scene in plan.scenes
        ])
        export = create_storyboard(request, reviewed=reviewed, audio_seconds=35)
        self.assertEqual([scene.beat for scene in export.scenes], [scene.beat for scene in plan.scenes])
        self.assertEqual(" ".join(scene.narration for scene in export.scenes), script)

    def test_train_visuals_and_grounding_when_art_is_unavailable(self):
        script = "An empty platform. In the valley, a small train rounds a bend. The train crosses a bridge."
        plan = make_storyboard(VideoRequest(script=script, style="cinematic"))
        self.assertEqual([scene.beat.kind for scene in plan.scenes], ["station", "train", "crossing"])
        unrelated = Visual(template="comparison", motion="highlight", prop="cloud", secondary="target")
        visual, = plan_batches("A coral colony builds a reef.", lambda *_: [unrelated])
        self.assertEqual((visual.action, visual.prop, visual.secondary), ("narration", "default", "default"))

    def test_keeps_source_and_covers_every_frame(self):
        text = "  Why begin?\n\nTry writing one small line first, then check how easy it feels.  "
        request = VideoRequest(script=text, aspect="9:16")
        plan = make_storyboard(request)
        self.assertEqual(plan, make_storyboard(request))
        self.assertEqual(plan.script, text)
        self.assertEqual((plan.width, plan.height), (720, 1280))
        self.assertEqual([scene.template for scene in plan.scenes], ["question_hook", "steps"])
        captions = [caption for scene in plan.scenes for caption in scene.captions]
        self.assertEqual(" ".join(caption.text for caption in captions).split(), text.split())
        self.assertEqual(captions[0].start, 0)
        self.assertEqual(captions[-1].end, plan.duration_in_frames)
        for previous, current in zip(captions, captions[1:]):
            self.assertEqual(previous.end, current.start)
        self.assertTrue(all(caption.end > caption.start for caption in captions))

    def test_audio_duration_drives_timing(self):
        request = VideoRequest(script="Start with one line.")
        plan = make_storyboard(request, audio_seconds=3.25)
        self.assertEqual(plan.timing, "audio_duration")
        self.assertEqual(plan.duration_in_frames, 78)
        with self.assertRaisesRegex(ValueError, "too short"):
            make_storyboard(request, audio_seconds=.1)

    def test_rejects_blank_scripts_and_unknown_options(self):
        with self.assertRaises(ValidationError):
            VideoRequest(script=" \n ")
        with self.assertRaises(ValidationError):
            VideoRequest(script="Hello", aspect="1:1")

    def test_phrase_boundaries_and_directed_visuals(self):
        request = VideoRequest(script="Start here. Now write one line.", aspect="9:16", resolution="1080p")
        plan = make_storyboard(request, caption_ends=[24, 69], visuals=[
            Visual(template="steps", motion="reveal", prop="stairs"),
            Visual(template="concept_diagram", motion="point", prop="checklist"),
        ])
        self.assertEqual((plan.width, plan.height), (1080, 1920))
        self.assertEqual((plan.timing, plan.planner), ("narration_phrases", "ollama"))
        self.assertEqual([(scene.start, scene.end) for scene in plan.scenes], [(0, 24), (24, 69)])
        self.assertEqual([scene.narration for scene in plan.scenes], ["Start here.", "Now write one line."])
        self.assertEqual([scene.prop for scene in plan.scenes], ["stairs", "checklist"])
        with self.assertRaisesRegex(ValueError, "in order"):
            make_storyboard(request, caption_ends=[24, 24])

    def test_director_falls_back_without_rewriting_narration(self):
        request = VideoRequest(script="Put down the phone.", planner="ollama")
        with patch("studio.director.installed_models", return_value={QUALITY_MODEL}), patch(
            "studio.director.choose_visuals", side_effect=ValueError("bad response"),
        ):
            plan = create_storyboard(request)
        self.assertEqual(plan.planner, "rules")
        self.assertEqual(plan.scenes[0].narration, request.script)
        self.assertIn("offline rules", plan.planner_note)
        with self.assertRaises(ValidationError):
            Visual(template="unknown", motion="enter", prop="phone")

    def test_visual_style_and_semantic_actions(self):
        request = VideoRequest(
            script="When your brain expects discomfort, it reaches for a reward. Scroll on your phone. Climb one step.",
            style="whiteboard",
        )
        plan = make_storyboard(request, caption_ends=[25, 80, 118, 145], narration_aligned=True)
        self.assertEqual(plan.style, "whiteboard")
        self.assertEqual(plan.timing, "narration_aligned")
        self.assertEqual([(scene.prop, scene.action) for scene in plan.scenes], [
            ("brain", "connect"), ("phone", "scroll"), ("stairs", "climb"),
        ])
        self.assertEqual(plan.scenes[0].secondary, "reward")

    def test_model_tiers_and_fallback_to_installed_model(self):
        with patch.dict("studio.director.os.environ", {"STUDIO_OLLAMA_MODEL": "custom"}):
            self.assertEqual(model_for("quality", {QUALITY_MODEL, FAST_MODEL}), QUALITY_MODEL)
            self.assertEqual(model_for("fast", {QUALITY_MODEL, FAST_MODEL}), FAST_MODEL)
            self.assertEqual(model_for("quality", {FAST_MODEL}), FAST_MODEL)
            self.assertEqual(model_for("quality", {"custom", QUALITY_MODEL}), "custom")
            self.assertIsNone(model_for("quality", set()))

    def test_comparison_shows_the_named_objects_in_script_order(self):
        request = VideoRequest(script="Instead of tackling the whole checklist, set a timer.")
        scene = make_storyboard(request).scenes[0]
        self.assertEqual((scene.action, scene.prop, scene.secondary), ("compare", "checklist", "clock"))

    def test_motion_graphics_charts_explicit_comparisons_only(self):
        request = VideoRequest(
            script="Completion rose from 20 percent to 65.5 percent, with a shorter checklist. Start with a small step.",
            style="motion_graphics",
        )
        chart, steps = make_storyboard(request).scenes
        self.assertEqual((chart.metric.start, chart.metric.end, chart.metric.unit), (20, 65.5, "%"))
        self.assertEqual((chart.metric.start_label, chart.metric.end_label), ("20%", "65.5%"))
        self.assertIsNone(steps.metric)
        count = comparison_metric("It went from 1,200 to 850.")
        self.assertEqual((count.start, count.end_label), (1200, "850"))
        for text in ("It grew by 12%.", "From 70% to 110%.", "From 20% to 65 items.", "From 5 to 2 million."):
            with self.subTest(text=text):
                self.assertIsNone(comparison_metric(text))

    def test_typography_keeps_caption_cues_and_original_word_order(self):
        request = VideoRequest(
            script="One step is enough. Start with an action you can finish today.",
            style="kinetic_typography", aspect="9:16",
        )
        plan = make_storyboard(request, caption_ends=[30, 100, 111], narration_aligned=True)
        self.assertEqual(plan.style, "kinetic_typography")
        cues = [cue for scene in plan.scenes for cue in scene.captions]
        self.assertEqual(" ".join(cue.text for cue in cues), request.script)
        self.assertEqual([(cue.start, cue.end) for cue in cues], [(0, 30), (30, 100), (100, 111)])
