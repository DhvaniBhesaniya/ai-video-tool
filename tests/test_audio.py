import unittest
import wave
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from studio.audio import speech_boundaries
from studio.sound import SAMPLE_RATE, write_sound_design
from studio.storyboard import VideoRequest, make_storyboard


class AudioTests(unittest.TestCase):
    def test_caption_boundaries_use_phoneme_onsets(self):
        spoken = [SimpleNamespace(phoneme=label, start=index * .1) for index, label in enumerate("a b c")]
        self.assertEqual(speech_boundaries(["one", "two", "three"], [["one", "two"], ["three"]], spoken, .8), [.4, .8])
        self.assertIsNone(speech_boundaries(["one", "two"], [["one"], ["two"]], spoken, .8))

    def test_fused_phonemes_can_still_be_aligned(self):
        realized = [SimpleNamespace(phoneme=label, start=index * .1) for index, label in enumerate("abc d")]
        self.assertEqual(
            speech_boundaries(["one", "two", "three"], [["one", "two"], ["three"]], realized, .7, lambda _: "a bc"),
            [.4, .7],
        )

    def test_sound_effects_are_deterministic_and_follow_video_length(self):
        plan = make_storyboard(VideoRequest(script="Set a timer for two minutes. Climb one step."))
        with TemporaryDirectory() as folder:
            first = Path(folder) / "first.wav"
            second = Path(folder) / "second.wav"
            self.assertTrue(write_sound_design(plan, first))
            self.assertTrue(write_sound_design(plan, second))
            self.assertEqual(first.read_bytes(), second.read_bytes())
            with wave.open(str(first), "rb") as stream:
                self.assertEqual(stream.getnframes(), round(plan.duration_in_frames * SAMPLE_RATE / plan.fps))
                self.assertNotEqual(set(stream.readframes(stream.getnframes())), {0})
