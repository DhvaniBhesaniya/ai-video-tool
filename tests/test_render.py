import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from studio.audio_edit import AudioEdit
from studio.render import prepare_narration, write_json
from studio.storyboard import SceneDirective, VideoRequest


class RenderStateTests(unittest.TestCase):
    def test_authored_narration_preserves_scene_grouping(self):
        request = VideoRequest(script="A tree waited. It listened.\n\nThe rain came.",
                               directives=[SceneDirective(authored=True, end_seconds=5),
                                           SceneDirective(authored=True, end_seconds=9)])
        with TemporaryDirectory() as folder:
            work = Path(folder)
            original = work / "narration.wav"
            fitted = work / "scene-narration.wav"
            with patch("studio.render.cached_narration", return_value=(original, [56, 98], {}, True, None)) as synthesize, \
                    patch("studio.render.fit_scene_narration", return_value=fitted) as fit:
                audio, _, _ = prepare_narration(work, request, None, "kokoro", AudioEdit(), lambda _: None)
            self.assertEqual(audio, fitted)
            self.assertTrue(synthesize.call_args.kwargs["authored"])
            self.assertEqual(fit.call_args.args[:3], (work, request, original))

    def test_windows_busy_status_file_is_replaced_after_retry(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "job.json"
            path.write_text('{"state":"running"}', encoding="utf-8")
            busy = PermissionError("Destination file is in use")
            busy.winerror = 5
            replace = Path.replace
            calls = 0

            def replace_after_reader_closes(source, destination):
                nonlocal calls
                calls += 1
                if calls == 1:
                    raise busy
                return replace(source, destination)

            with patch.object(Path, "replace", replace_after_reader_closes), patch("studio.render.sleep"):
                write_json(path, {"state": "complete"})

            self.assertEqual(calls, 2)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"state": "complete"})
            self.assertFalse(path.with_suffix(".tmp").exists())
