import contextlib
import io
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import download

URL = "https://music.apple.com/us/album/example/42?i=45"
WORKER = """import argparse, json, sys
from pathlib import Path
p = argparse.ArgumentParser()
p.add_argument('--output')
args, _ = p.parse_known_args()
path = Path(args.output) / 'Track.flac'
path.write_bytes(b'fixture')
print(json.dumps(dict(event='track', path=str(path))), flush=True)
if sys.stdin.readline().strip() == 'saved':
    path.unlink()
    print(json.dumps(dict(event='done', count=1, failed=0)), flush=True)
"""


class DownloadTests(unittest.TestCase):
    def test_catalog_links_are_normalized(self):
        self.assertEqual(download.catalog_url(URL + "&tracking=1"), URL)
        with self.assertRaises(ValueError):
            download.catalog_url("https://music.apple.com.example.org/us/song/45")

    def test_check_link_does_not_need_credentials_or_a_download_worker(self):
        with (
            patch.dict(os.environ, {}, clear=True),
            patch.object(download, "run") as worker,
            contextlib.redirect_stdout(io.StringIO()) as output,
        ):
            self.assertEqual(download.main([URL + "&tracking=1", "--check-link"]), 0)
        worker.assert_not_called()
        self.assertEqual(output.getvalue(), URL + "\n")

    def test_multiple_track_ids_make_album_track_links_ambiguous(self):
        for suffix in ("&i=46", "&i="):
            with self.subTest(suffix=suffix), self.assertRaisesRegex(ValueError, "more than one track ID"):
                download.catalog_url(URL + suffix)

    def test_empty_track_parameter_does_not_expand_to_a_whole_album(self):
        album = "https://music.apple.com/us/album/example/42"
        self.assertEqual(download.catalog_url(album), album)
        with self.assertRaisesRegex(ValueError, "Invalid track ID"):
            download.catalog_url(album + "?i=")

    def test_album_slug_on_a_song_url_does_not_allow_an_album_track_id(self):
        song = "https://music.apple.com/us/song/album/42"
        self.assertEqual(download.catalog_url(song), song)
        with self.assertRaisesRegex(ValueError, "Invalid track ID"):
            download.catalog_url(song + "?i=45")

    def test_missing_worker_settings_leave_no_work_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with patch.dict(os.environ, {"APPLE_MUSIC_COOKIES": "test"}, clear=True):
                with self.assertRaisesRegex(KeyError, "APPLE_MUSIC_WRAPPER_URL"):
                    download.run(root / "worker.py", URL, root, 2)
            self.assertEqual(list(root.iterdir()), [])

    def test_saved_track_survives_ack_and_existing_file_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            worker = root / "worker.py"
            worker.write_text(WORKER)
            (root / "Track.flac").write_bytes(b"previous")
            with patch.dict(os.environ, APPLE_MUSIC_COOKIES="test", APPLE_MUSIC_WRAPPER_URL="test"):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(download.run(worker, URL, root, 2), 0)
            self.assertEqual((root / "Track.flac").read_bytes(), b"previous")
            self.assertEqual((root / "Track (2).flac").read_bytes(), b"fixture")
            self.assertFalse(list(root.glob(".samery-*")))

    def test_invalid_worker_response_reports_tracks_already_saved(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            worker = root / "worker.py"
            worker.write_text(WORKER + "\nprint('private text, not a JSON event', flush=True)\n")
            with (
                patch.dict(os.environ, APPLE_MUSIC_COOKIES="test", APPLE_MUSIC_WRAPPER_URL="test"),
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(io.StringIO()) as errors,
            ):
                self.assertEqual(download.run(worker, URL, root, 2), 1)
            self.assertEqual((root / "Track.flac").read_bytes(), b"fixture")
            self.assertIn("Invalid worker response.", errors.getvalue())
            self.assertIn("Download incomplete. Saved 1 file(s).", errors.getvalue())
            self.assertNotIn("private text", errors.getvalue())

    def test_worker_closing_ack_pipe_keeps_the_saved_track_and_reports_partial_result(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            worker = root / "worker.py"
            program = WORKER.split("if sys.stdin.readline()", 1)[0].replace(
                "import argparse, json, sys",
                "import argparse, json, os, sys\nos.close(0)",
            )
            worker.write_text(program)
            with (
                patch.dict(os.environ, APPLE_MUSIC_COOKIES="test", APPLE_MUSIC_WRAPPER_URL="test"),
                contextlib.redirect_stdout(io.StringIO()) as output,
                contextlib.redirect_stderr(io.StringIO()) as errors,
            ):
                self.assertEqual(download.run(worker, URL, root, 2), 1)
            self.assertEqual((root / "Track.flac").read_bytes(), b"fixture")
            self.assertIn("Saved: 'Track.flac'", output.getvalue())
            self.assertIn("Download incomplete. Saved 1 file(s).", errors.getvalue())

    def test_album_filenames_use_tags_and_disc_track_numbers(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            work = root / "work"
            work.mkdir()
            source = work / "0123456789abcdef-original.flac"
            source.write_bytes(b"fixture")
            event = dict(path=str(source), title="Generated / Track", artist="Generated: Artist",
                         disc=2, track=3)
            saved = download.save_track(event, work, root, ordered=True)
            self.assertEqual(saved.name, "02-03 Generated Artist - Generated Track.flac")
            self.assertEqual(saved.read_bytes(), b"fixture")

    def test_inconsistent_completion_summary_preserves_saved_track(self):
        summaries = (
            "count=2, failed=0",
            "failed=0",
            "count=True, failed=0",
            "count=1",
            "count=1, failed=False",
        )
        for summary in summaries:
            with self.subTest(summary=summary), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                worker = root / "worker.py"
                worker.write_text(WORKER.replace("count=1, failed=0", summary))
                stderr = io.StringIO()
                with patch.dict(os.environ, APPLE_MUSIC_COOKIES="test", APPLE_MUSIC_WRAPPER_URL="test"):
                    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(stderr):
                        self.assertEqual(download.run(worker, URL, root, 2), 1)
                self.assertEqual((root / "Track.flac").read_bytes(), b"fixture")
                self.assertIn("Download incomplete. Saved 1 file(s).", stderr.getvalue())
                self.assertTrue(list(root.glob(".samery-*")))

    def test_partial_download_reports_known_error_once_without_exposing_worker_text(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            worker = root / "worker.py"
            worker.write_text(WORKER + """
for code in ('wrapper_unavailable', 'wrapper_unavailable', 'sensitive-unknown-code', {}):
    print(json.dumps(dict(event='track_error', code=code, detail='sensitive-detail')))
""")
            stderr = io.StringIO()
            with patch.dict(os.environ, APPLE_MUSIC_COOKIES="test", APPLE_MUSIC_WRAPPER_URL="test"):
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(stderr):
                    self.assertEqual(download.run(worker, URL, root, 2), 1)
            self.assertEqual((root / "Track.flac").read_bytes(), b"fixture")
            self.assertEqual(stderr.getvalue().count("wrapper_unavailable:"), 1)
            self.assertIn("Saved 1 file(s)", stderr.getvalue())
            self.assertNotIn("sensitive", stderr.getvalue())

    def test_track_outside_working_directory_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            work = root / "work"
            work.mkdir()
            outside = root / "outside.flac"
            outside.write_bytes(b"fixture")
            with self.assertRaises(ValueError):
                download.save_track({"path": str(outside)}, work, root)


if __name__ == "__main__":
    unittest.main()

