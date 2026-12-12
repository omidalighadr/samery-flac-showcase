import argparse
import asyncio
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

from samery_flac.cli import EngineError, checksum, run


class OfflineResumeTest(unittest.TestCase):
    def test_completed_download_can_be_verified_without_cookies(self):
        with tempfile.TemporaryDirectory() as directory:
            job = Path(directory) / "song-us-123"
            track = job / "0001-123"
            track.mkdir(parents=True)
            audio = track / "audio.flac"
            audio.write_bytes(b"fLaC sample fixture")
            (job / "manifest.json").write_text(
                json.dumps({"tracks": [{"id": "123"}]}), encoding="utf-8"
            )
            (track / "track.json").write_text(
                json.dumps({"id": "123", "sha256": checksum(audio)}), encoding="utf-8"
            )
            args = argparse.Namespace(
                command="download", url="https://music.apple.com/us/song/123", output=directory, cookies=None
            )
            with redirect_stdout(StringIO()) as output:
                self.assertEqual(asyncio.run(run(args)), 0)
            self.assertIn("Already verified · 123", output.getvalue())
            self.assertIn("1/1 verified", output.getvalue())

            audio.write_bytes(b"changed fixture")
            with self.assertRaisesRegex(EngineError, "SAMERY_APPLE_COOKIES"):
                asyncio.run(run(args))
