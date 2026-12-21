import asyncio
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from samery_flac.audio import pcm_hash, to_flac
from samery_flac.cli import AppleLink
from samery_flac.mp4 import ContainerError, boxes, encrypted_ranges, restore_alac


class LinksTest(unittest.TestCase):
    def test_album_track_uses_song_id(self):
        link = AppleLink.parse("https://music.apple.com/us/album/demo/100?i=200&ls=1")
        self.assertEqual(link.url, "https://music.apple.com/us/song/200")

    def test_unrelated_hosts_are_rejected(self):
        with self.assertRaises(ValueError):
            AppleLink.parse("https://music.apple.com.example.org/us/song/100")


class AudioHashTest(unittest.TestCase):
    def test_invalid_and_empty_pcm_hashes_are_rejected(self):
        for digest in (b"malformed", b"SHA256=e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"):
            with self.subTest(digest=digest), patch("samery_flac.audio.subprocess.run") as process:
                process.return_value.stdout = digest
                with self.assertRaises(ValueError):
                    pcm_hash(Path("fixture.m4a"), "ffmpeg")


class FragmentTableTest(unittest.TestCase):
    def test_truncated_box(self):
        with self.assertRaises(ContainerError):
            list(boxes(b"\x00\x00\x00\x10test"))

    def test_range_cannot_escape_packet(self):
        data = bytes.fromhex("00000002 00000001 0001 0000 00000040")
        with self.assertRaises(ContainerError):
            encrypted_ranges(data, [32])

    def test_partial_block_is_preserved(self):
        data = bytes.fromhex("00000002 00000001 0001 0003 00000021")
        self.assertEqual(encrypted_ranges(data, [36]), [(3, 32)])


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "Requires FFmpeg and ffprobe")
class AudioTest(unittest.TestCase):
    def test_stream_copy_and_flac_preserve_samples(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            source = root / "input.m4a"
            recovered = root / "recovered.m4a"
            subprocess.run(
                [
                    "ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
                    "-c:a", "alac", "-movflags", "+empty_moov+default_base_moof+frag_keyframe", str(source),
                ],
                check=True,
                capture_output=True,
            )
            asyncio.run(restore_alac(source, recovered, None, False, "ffmpeg"))
            result, quality = to_flac(recovered, "ffmpeg", "ffprobe")
            self.assertEqual(pcm_hash(source, "ffmpeg"), pcm_hash(result, "ffmpeg"))
            self.assertEqual(quality, {"bit_depth": 16, "sample_rate": 44100})
