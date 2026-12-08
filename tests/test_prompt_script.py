import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from studio import directions, prompt_script
from studio.director import create_storyboard, visual_prompt
from studio.storyboard import SceneDirective, VideoRequest, Visual, apply_directive, script_groups

PROMPT = """---
title: The Last Train
format: shorts
style: cinematic
captions: karaoke
voice: kokoro/michael
music: calm
length: 1:30
direction: auto
mood: dark, slow
avoid: gore
---
## Scene 1 (hook)
NARRATION: It was 11:47 PM when the last train left. Nobody was on the platform.
VISUAL: empty platform at night, fog, flickering lamp
CAMERA: slow push in
TRANSITION: fade to black
TEXT: 11:47 PM
SEARCH: foggy train platform night; old station lamp

## Scene 2
NARRATION: Then the lights went out.
CAMERA: hold
TRANSITION: flash
"""


class PromptScriptTests(unittest.TestCase):
    def test_markdown_brief_preserves_authored_scenes_and_spoken_lines(self):
        pasted = (
            '**Title: A Little Tree** **Duration:** 12 seconds **Visual Style:** Minimalist whiteboard. '
            '**Creative Direction:** Growth and patience. **Scene 1 (0–5 seconds)** '
            '"A little tree was impatient. It wanted to grow." **Visual:** A sapling reaches upward. '
            '**Scene 2 (5–12 seconds)** "It listened to the rain. Then it rested." '
            'Final on-screen text: **Grow at your own pace.** '
            '**Audio Direction:** Warm narration, piano and light rainfall. '
            '**Video Format:** Vertical 1080 × 1920 with synchronized subtitles.'
        )
        parsed = prompt_script.parse(pasted)
        self.assertEqual(parsed.script, "A little tree was impatient. It wanted to grow.\n\nIt listened to the rain. Then it rested.")
        self.assertEqual([item.end_seconds for item in parsed.directives], [5, 12])
        self.assertEqual(parsed.directives[0].visual, "A sapling reaches upward.")
        self.assertEqual(parsed.directives[-1].headline, "Grow at your own pace.")
        self.assertEqual((parsed.settings["voice"], parsed.settings["music"], parsed.settings["sound_effects"]), ("kokoro", "piano", True))
        plan = create_storyboard(VideoRequest(script=parsed.script, directives=parsed.directives, style=parsed.settings["style"],
                                              aspect=parsed.settings["aspect"], resolution=parsed.settings["resolution"]))
        self.assertEqual((plan.width, plan.height, plan.duration_in_frames), (1080, 1920, 288))
        self.assertEqual([scene.end for scene in plan.scenes], [120, 288])

    def test_full_prompt_script_is_parsed_into_settings_narration_and_directives(self):
        parsed = prompt_script.parse(PROMPT)
        self.assertTrue(parsed.is_prompt_script)
        self.assertEqual(parsed.script, "It was 11:47 PM when the last train left. Nobody was on the platform.\n\nThen the lights went out.")
        self.assertEqual({key: parsed.settings[key] for key in ("aspect", "style", "caption_look", "voice", "music", "length_seconds")},
                         {"aspect": "9:16", "style": "cinematic", "caption_look": "karaoke", "voice": "kokoro_michael",
                          "music": "calm", "length_seconds": 90})
        self.assertEqual(parsed.settings["direction_value"], "auto | mood: dark, slow; avoid: gore")
        self.assertEqual(len(parsed.directives), len(script_groups(parsed.script)))
        first, second, third = parsed.directives
        self.assertEqual((first.camera, first.transition, first.headline), ("push_in", "fade", "11:47 PM"))
        self.assertEqual(first.queries, ["foggy train platform night", "old station lamp"])
        self.assertEqual((second.camera, second.transition, second.headline), ("push_in", "cut", ""))  # same scene, next sentence
        self.assertEqual((third.camera, third.transition), ("static", "flash"))
        self.assertEqual(parsed.warnings, [])

    def test_plain_script_passes_through_untouched(self):
        parsed = prompt_script.parse("Why is it so hard to start?\nYou scroll on your phone.")
        self.assertFalse(parsed.is_prompt_script)
        self.assertEqual(parsed.script, "Why is it so hard to start?\nYou scroll on your phone.")
        self.assertIsNone(parsed.directives)

    def test_narration_lines_without_headings_each_start_a_scene(self):
        parsed = prompt_script.parse("NARRATION: First line.\nVISUAL: a desert road\nNARRATION: Second line.\nCAMERA: pan left")
        self.assertEqual(parsed.script, "First line.\n\nSecond line.")
        self.assertEqual([item.visual for item in parsed.directives], ["a desert road", ""])
        self.assertEqual(parsed.directives[1].camera, "pan_left")

    def test_unknown_values_warn_and_scenes_without_narration_are_skipped(self):
        parsed = prompt_script.parse("---\nformat: square\nfoo: bar\n---\n## Scene 1\nVISUAL: only a picture\n## Scene 2\n"
                                     "NARRATION: Hello there.\nCAMERA: barrel roll\nTEXT: " + "x" * 80)
        self.assertEqual(parsed.script, "Hello there.")
        self.assertEqual(parsed.directives[0].camera, "auto")
        self.assertEqual(len(parsed.directives[0].headline), 60)
        joined = " ".join(parsed.warnings)
        for fragment in ("Unknown format", "unknown setting 'foo'", "Scene 1 has no NARRATION", "unknown camera", "shortened"):
            self.assertIn(fragment, joined)

    def test_hindi_narration_keeps_devanagari_and_danda_splits(self):
        parsed = prompt_script.parse("## Scene 1\nNARRATION: रात के बारह बजे थे। स्टेशन खाली था।\nVISUAL: empty station at night")
        self.assertEqual(len(parsed.directives), 2)
        self.assertTrue(parsed.script.startswith("रात"))

    def test_bracket_and_vo_keys_are_accepted(self):
        parsed = prompt_script.parse("## Shot 1\n[VO: The sea was calm.]\n[SHOW: calm sea at dawn]")
        self.assertEqual((parsed.script, parsed.directives[0].visual), ("The sea was calm.", "calm sea at dawn"))


class DirectiveStoryboardTests(unittest.TestCase):
    def test_directives_override_visual_and_resolve_auto_camera_and_transition(self):
        parsed = prompt_script.parse(PROMPT)
        plan = create_storyboard(VideoRequest(script=parsed.script, style="cinematic", directives=parsed.directives))
        first, second, third = plan.scenes
        self.assertEqual((first.camera, first.transition, first.headline), ("push_in", "fade", "11:47 PM"))
        self.assertEqual(first.queries, ["foggy train platform night", "old station lamp"])
        self.assertEqual(second.queries, first.queries)  # the whole scene shares its SEARCH phrases
        self.assertEqual((third.camera, third.transition), ("static", "flash"))

    def test_auto_camera_and_transition_vary_deterministically(self):
        script = "One. Two. Three. Four. Five."
        plan = create_storyboard(VideoRequest(script=script))
        self.assertEqual([scene.transition for scene in plan.scenes], ["fade", "fade", "cut", "slide", "cut"])
        self.assertEqual([scene.camera for scene in plan.scenes], ["push_in", "pan_right", "pull_out", "pan_left", "push_in"])
        self.assertEqual(plan, create_storyboard(VideoRequest(script=script)))

    def test_mismatched_directives_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "no longer match"):
            VideoRequest(script="One. Two.", directives=[SceneDirective()])

    def test_apply_directive_leaves_choices_alone_when_empty(self):
        visual = Visual(template="steps", motion="point", camera="pan_left")
        self.assertEqual(apply_directive(visual, SceneDirective()), visual)

    def test_visual_hints_and_direction_reach_the_director_prompt(self):
        messages, schema = visual_prompt(["Line"], {"visual_hints": ["a red door"]}, "cinematic", direction="Slow and dark.")
        payload = json.loads(messages[-1]["content"])
        self.assertEqual(payload["creative_direction"], "Slow and dark.")
        self.assertEqual(payload["context"]["visual_hints"], ["a red door"])
        self.assertIn("camera", schema["$defs"]["Visual"]["properties"])


class DirectionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        path = Path(self.temporary.name) / "directions.json"
        base = {"mood": [], "camera": "auto", "transition": "auto", "pacing": "slow", "palette": "", "source": {"author": "a"}}
        path.write_text(json.dumps([
            {**base, "id": "night-dread", "title": "Night dread", "use_for": ["horror", "mystery"], "styles": ["cinematic"],
             "guidance": "Hold on dark empty spaces and let silence build.", "score": 8},
            {**base, "id": "bright-explainer", "title": "Bright explainer", "use_for": ["education", "science"],
             "styles": ["motion_graphics"], "guidance": "Clean diagrams that build one idea at a time.", "score": 9},
        ]), encoding="utf-8")
        for name, value in (("CARDS_FILE", path), ("STUDIO_CARDS_FILE", path.with_name("missing.json"))):
            patcher = patch.object(directions, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_auto_picks_the_card_matching_the_script(self):
        card, text = directions.resolve_direction("auto", "The ghost in the abandoned house screamed at night.", "cinematic")
        self.assertEqual(card.id, "night-dread")
        self.assertIn("Hold on dark empty spaces", text)
        card, _ = directions.resolve_direction("auto", "Learn how an atom stores energy, step by step.", "motion_graphics")
        self.assertEqual(card.id, "bright-explainer")

    def test_auto_without_a_match_gives_no_guidance(self):
        self.assertEqual(directions.resolve_direction("auto", "Hello.", "stickman"), (None, None))

    def test_card_id_with_notes_and_free_text(self):
        card, text = directions.resolve_direction("night-dread | avoid: gore", "x", "cinematic")
        self.assertEqual(card.id, "night-dread")
        self.assertTrue(text.endswith("Also: avoid: gore"))
        self.assertEqual(directions.resolve_direction("warm, hopeful, sunrise colours", "x", "cinematic"),
                         (None, "warm, hopeful, sunrise colours"))
        self.assertEqual(directions.resolve_direction("  ", "x", "cinematic"), (None, None))

    def test_bundled_studio_cards_cover_story_genres(self):
        patch.stopall()
        ids = {card.id for card in directions.cards()}
        self.assertTrue({"night-dread", "archive-documentary", "storybook-tale"} <= ids)
        card, _ = directions.resolve_direction("auto", "The ghost in the abandoned house screamed at night.", "cinematic")
        self.assertEqual(card.id, "night-dread")

    def test_invalid_cards_are_skipped(self):
        directions.CARDS_FILE.write_text(json.dumps([{"id": "Bad Id"}]), encoding="utf-8")
        self.assertEqual(directions.cards(), ())


if __name__ == "__main__":
    unittest.main()
