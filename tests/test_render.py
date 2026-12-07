import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from studio.render import write_json


class RenderStateTests(unittest.TestCase):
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
