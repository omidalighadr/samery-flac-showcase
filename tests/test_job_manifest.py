import json
from pathlib import Path
import tempfile
import unittest

from samery_flac.cli import EngineError, read_plan


class JobManifestTest(unittest.TestCase):
    def test_reads_track_order_and_repeated_tracks(self):
        plan = {"tracks": [{"id": "2"}, {"id": "1"}, {"id": "2"}]}
        with tempfile.TemporaryDirectory() as directory:
            job = Path(directory)
            (job / "manifest.json").write_text(json.dumps(plan), encoding="utf-8")
            self.assertEqual(read_plan(job), plan)

    def test_rejects_malformed_manifests(self):
        invalid_manifests = (
            '{"tracks":',
            "null",
            "{}",
            '{"tracks": []}',
            '{"tracks": [42]}',
            '{"tracks": [{"id": 42}]}',
            '{"tracks": [{"id": "../42"}]}',
        )
        with tempfile.TemporaryDirectory() as directory:
            job = Path(directory)
            manifest = job / "manifest.json"
            for content in invalid_manifests:
                with self.subTest(content=content):
                    manifest.write_text(content, encoding="utf-8")
                    with self.assertRaisesRegex(EngineError, "manifest.json.*another output folder"):
                        read_plan(job)
                    self.assertEqual(manifest.read_text(encoding="utf-8"), content)
