import unittest

from pydantic import ValidationError

from studio.storyboard import VideoRequest, make_storyboard


class StoryboardTests(unittest.TestCase):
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
