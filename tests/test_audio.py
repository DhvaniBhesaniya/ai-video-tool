import unittest
import wave
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from studio.audio import measured_word_starts, speech_boundaries, windows_word_starts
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

    def test_measured_words_are_only_used_when_they_fit_the_phrase(self):
        units = [SimpleNamespace(phoneme="a", start=.02), SimpleNamespace(phoneme=" ", start=.14),
                 SimpleNamespace(phoneme="bc", start=.25), SimpleNamespace(phoneme=" ", start=.4),
                 SimpleNamespace(phoneme="d", start=.5)]
        self.assertEqual(measured_word_starts(units, 3, 0), [0, 6, 12])
        self.assertEqual(measured_word_starts(units, 2, 0), [None, None])
        request = VideoRequest(script="One two three.", caption_look="karaoke")
        measured = make_storyboard(request, caption_ends=[16], word_starts=[0, 6, 12])
        self.assertEqual(measured.scenes[0].captions[0].word_starts, [0, 6, 12])
        crossed = make_storyboard(request, caption_ends=[10], word_starts=[0, 6, 12])
        self.assertIsNone(crossed.scenes[0].captions[0].word_starts)

    def test_windows_word_events_use_utf16_positions(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "phrase.timing"
            path.write_text("0,1000000\n5,3000000\n", encoding="utf-8")
            self.assertEqual(windows_word_starts("🔔go now", path, .5), [14, 19])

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
