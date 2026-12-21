import argparse
import asyncio
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

from samery_flac.cli import AppleLink, EngineError, checksum, read_plan, run, verified_track


class JobManifestTest(unittest.TestCase):
    def test_reads_track_order_and_repeated_tracks(self):
        plan = {"tracks": [{"id": "2"}, {"id": "1"}, {"id": "2"}]}
        with tempfile.TemporaryDirectory() as directory:
            job = Path(directory)
            (job / "manifest.json").write_text(json.dumps(plan), encoding="utf-8")
            self.assertEqual(read_plan(job), plan)

    def test_status_reports_json_counts_without_cookies(self):
        with tempfile.TemporaryDirectory() as directory:
            job = Path(directory) / "song-us-123"
            job.mkdir()
            (job / "manifest.json").write_text('{"tracks": [{"id": "123"}]}', encoding="utf-8")
            args = argparse.Namespace(
                command="status", url="https://music.apple.com/us/song/123",
                output=directory, json=True, require_complete=False,
            )
            with redirect_stdout(StringIO()) as output:
                self.assertEqual(asyncio.run(run(args)), 0)
            self.assertEqual(json.loads(output.getvalue()), {"verified": 0, "total": 1, "remaining": 1})

    def test_status_details_preserve_order_and_distinguish_repeated_tracks(self):
        with tempfile.TemporaryDirectory() as directory:
            job = Path(directory) / "album-us-123"
            first = job / "0001-456"
            first.mkdir(parents=True)
            plan = {"tracks": [{"id": "456"}, {"id": "789"}, {"id": "456"}]}
            (job / "manifest.json").write_text(json.dumps(plan), encoding="utf-8")
            audio = first / "audio.flac"
            audio.write_bytes(b"fLaC sample fixture")
            (first / "track.json").write_text(
                json.dumps({"id": "456", "sha256": checksum(audio)}), encoding="utf-8"
            )
            args = argparse.Namespace(command="status", url="https://music.apple.com/us/album/123",
                                      output=directory, json=True, details=True, require_complete=True)
            with redirect_stdout(StringIO()) as output:
                self.assertEqual(asyncio.run(run(args)), 2)
            report = json.loads(output.getvalue())
            self.assertEqual(report["remaining"], 2)
            self.assertEqual(report["tracks"], [
                {"position": 1, "id": "456", "verified": True},
                {"position": 2, "id": "789", "verified": False},
                {"position": 3, "id": "456", "verified": False},
            ])

    def test_status_uses_exit_code_two_for_incomplete_jobs_when_requested(self):
        with tempfile.TemporaryDirectory() as directory:
            job = Path(directory) / "song-us-123"
            track = job / "0001-123"
            track.mkdir(parents=True)
            (job / "manifest.json").write_text('{"tracks": [{"id": "123"}]}', encoding="utf-8")
            args = argparse.Namespace(
                command="status", url="https://music.apple.com/us/song/123",
                output=directory, json=True, require_complete=True,
            )
            with redirect_stdout(StringIO()) as output:
                self.assertEqual(asyncio.run(run(args)), 2)
            self.assertEqual(json.loads(output.getvalue())["remaining"], 1)

            audio = track / "audio.flac"
            audio.write_bytes(b"fLaC sample fixture")
            (track / "track.json").write_text(
                json.dumps({"id": "123", "sha256": checksum(audio)}), encoding="utf-8"
            )
            with redirect_stdout(StringIO()) as output:
                self.assertEqual(asyncio.run(run(args)), 0)
            self.assertEqual(json.loads(output.getvalue())["remaining"], 0)

    def test_status_and_resume_reject_a_manifest_from_another_link(self):
        with tempfile.TemporaryDirectory() as directory:
            job = Path(directory) / "album-us-123"
            job.mkdir()
            manifest = job / "manifest.json"
            args = argparse.Namespace(
                command="status", url="https://music.apple.com/us/album/123",
                output=directory, json=True, require_complete=False,
            )
            for source in ("https://music.apple.com/us/album/999",
                           "https://music.apple.com/gb/album/123", None):
                content = json.dumps({"source": source, "tracks": [{"id": "456"}]})
                manifest.write_text(content, encoding="utf-8")
                for command in ("status", "download"):
                    with self.subTest(source=source, command=command), patch(
                        "samery_flac.cli.AppleWorker", side_effect=AssertionError("Worker must stay offline")
                    ) as worker:
                        args.command = command
                        with self.assertRaisesRegex(EngineError, "manifest.json"):
                            asyncio.run(run(args))
                        worker.assert_not_called()
                        self.assertEqual(manifest.read_text(encoding="utf-8"), content)

    def test_song_job_rejects_an_unrelated_or_multiple_track_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            job = Path(directory) / "song-us-123"
            job.mkdir()
            manifest = job / "manifest.json"
            args = argparse.Namespace(
                command="status", url="https://music.apple.com/us/song/123",
                output=directory, json=True, require_complete=False,
            )
            for tracks in ([{"id": "456"}], [{"id": "123"}, {"id": "123"}]):
                with self.subTest(tracks=tracks):
                    manifest.write_text(json.dumps({"tracks": tracks}), encoding="utf-8")
                    with self.assertRaisesRegex(EngineError, "manifest.json"):
                        asyncio.run(run(args))

    def test_status_accepts_a_saved_source_with_an_equivalent_apple_link(self):
        with tempfile.TemporaryDirectory() as directory:
            job = Path(directory) / "song-us-123"
            job.mkdir()
            plan = {"source": "https://music.apple.com/us/album/example/789?i=123",
                    "tracks": [{"id": "123"}]}
            (job / "manifest.json").write_text(json.dumps(plan), encoding="utf-8")
            args = argparse.Namespace(
                command="status", url="https://music.apple.com/us/song/123",
                output=directory, json=True, require_complete=False,
            )
            with redirect_stdout(StringIO()) as output:
                self.assertEqual(asyncio.run(run(args)), 0)
            self.assertEqual(json.loads(output.getvalue())["total"], 1)

    def test_invalid_fresh_catalog_does_not_leave_a_poisoned_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            args = argparse.Namespace(command="download", url="https://music.apple.com/us/album/123",
                                      output=directory, timeout=60)
            with patch("samery_flac.cli.AppleWorker"), patch(
                "samery_flac.cli.get_catalog", AsyncMock(return_value={"tracks": []})
            ), self.assertRaisesRegex(EngineError, "invalid track list"):
                asyncio.run(run(args))
            self.assertFalse((Path(directory) / "album-us-123" / "manifest.json").exists())

    def test_status_can_filter_details_without_changing_collection_counts(self):
        with tempfile.TemporaryDirectory() as directory:
            job = Path(directory) / "album-us-123"
            track = job / "0001-456"
            track.mkdir(parents=True)
            (job / "manifest.json").write_text(json.dumps({"tracks": [{"id": "456"}, {"id": "789"}]}))
            audio = track / "audio.flac"
            audio.write_bytes(b"fLaC sample fixture")
            (track / "track.json").write_text(json.dumps({"id": "456", "sha256": checksum(audio)}))
            args = argparse.Namespace(command="status", url="https://music.apple.com/us/album/123",
                                      output=directory, json=True, details=True, remaining_only=True,
                                      require_complete=True)
            with redirect_stdout(StringIO()) as out:
                self.assertEqual(asyncio.run(run(args)), 2)
            self.assertEqual(json.loads(out.getvalue()), {"verified": 1, "total": 2, "remaining": 1,
                "tracks": [{"position": 2, "id": "789", "verified": False}]})

    def test_status_can_include_saved_titles_without_a_catalog_request(self):
        with tempfile.TemporaryDirectory() as directory:
            job = Path(directory) / "album-us-123"
            job.mkdir()
            (job / "manifest.json").write_text(json.dumps({"tracks": [{"id": "456", "title": "First"}, {"id": "789"}]}))
            args = argparse.Namespace(command="status", url="https://music.apple.com/us/album/123",
                                      output=directory, json=True, details=True, titles=True,
                                      require_complete=False)
            with redirect_stdout(StringIO()) as out, patch("samery_flac.cli.AppleWorker") as worker:
                self.assertEqual(asyncio.run(run(args)), 0)
            worker.assert_not_called()
            self.assertEqual([row["title"] for row in json.loads(out.getvalue())["tracks"]], ["First", ""])

    def test_receipt_source_must_identify_the_expected_song_when_present(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory) / "0001-123"
            folder.mkdir()
            audio = folder / "audio.flac"
            audio.write_bytes(b"fLaC sample fixture")
            link = AppleLink("us", "song", "123")
            receipt = {"id": "123", "sha256": checksum(audio)}
            for source, expected in ((None, False), ("https://music.apple.com/us/song/999", False),
                                      ("https://music.apple.com/gb/song/123", False),
                                      ("https://music.apple.com/us/song/123", True)):
                with self.subTest(source=source):
                    (folder / "track.json").write_text(json.dumps({**receipt, "source": source}))
                    self.assertEqual(verified_track(folder, link), expected)
            (folder / "track.json").write_text(json.dumps(receipt))
            self.assertTrue(verified_track(folder, link))

    def test_receipt_requires_a_flac_header_even_if_the_checksum_matches(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory) / "0001-123"
            folder.mkdir()
            audio = folder / "audio.flac"
            audio.write_bytes(b"not an audio file")
            (folder / "track.json").write_text(json.dumps({"id": "123", "sha256": checksum(audio)}))
            self.assertFalse(verified_track(folder))

    def test_receipt_with_invalid_or_stale_lyrics_hash_is_not_verified(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory) / "0001-123"
            folder.mkdir()
            audio = folder / "audio.flac"
            audio.write_bytes(b"fLaC sample fixture")
            lyrics = folder / "lyrics.lrc"
            lyrics.write_bytes(b"[00:00.00]Test line")
            receipt = {"id": "123", "sha256": checksum(audio)}
            for digest, expected in ((None, True), ("", False), ([], False), ("0" * 64, False),
                                     (checksum(lyrics), True)):
                with self.subTest(digest=digest):
                    (folder / "track.json").write_text(
                        json.dumps({**receipt, "lyrics_sha256": digest}), encoding="utf-8"
                    )
                    self.assertEqual(verified_track(folder), expected)

    def test_conversion_rejects_existing_output_before_opening_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            destination = root / "existing.flac"
            destination.write_bytes(b"existing")
            args = argparse.Namespace(command="convert", source=str(root / "missing.m4a"),
                                      destination=str(destination))
            with self.assertRaisesRegex(EngineError, "destination already exists"):
                asyncio.run(run(args))
            self.assertEqual(destination.read_bytes(), b"existing")

    def test_conversion_rejects_a_dangling_output_symlink(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            absent = root / "absent.flac"
            destination = root / "destination.flac"
            destination.symlink_to(absent)
            args = argparse.Namespace(command="convert", source=str(root / "missing.m4a"),
                                      destination=str(destination))
            with self.assertRaisesRegex(EngineError, "destination already exists"):
                asyncio.run(run(args))
            self.assertFalse(absent.exists())

    def test_conversion_explains_missing_source_and_output_folder(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "input.m4a"
            destination = root / "missing-folder" / "output.flac"
            args = argparse.Namespace(command="convert", source=str(source), destination=str(destination))
            with self.assertRaisesRegex(EngineError, "ALAC source is missing"):
                asyncio.run(run(args))
            source.write_bytes(b"input fixture")
            with self.assertRaisesRegex(EngineError, "output folder does not exist"):
                asyncio.run(run(args))
            self.assertFalse(destination.parent.exists())

    def test_offline_conversion_passes_custom_executable_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "input.m4a"
            source.write_bytes(b"input fixture")
            destination = root / "output.flac"

            def convert(staged_source, ffmpeg, ffprobe):
                self.assertEqual((ffmpeg, ffprobe), ("custom FFmpeg", "/tools/custom ffprobe"))
                output = staged_source.with_suffix(".flac")
                output.write_bytes(b"fLaC fixture")
                return output, {"bit_depth": 16, "sample_rate": 44100}

            args = argparse.Namespace(command="convert", source=str(source), destination=str(destination),
                                      ffmpeg="custom FFmpeg", ffprobe="/tools/custom ffprobe")
            with patch("samery_flac.audio.to_flac", side_effect=convert), redirect_stdout(StringIO()):
                self.assertEqual(asyncio.run(run(args)), 0)
            self.assertEqual(destination.read_bytes(), b"fLaC fixture")

    def test_conversion_preserves_output_created_while_encoding(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.m4a"
            source.write_bytes(b"input fixture")
            destination = root / "output.flac"

            def convert(staged_source, ffmpeg, ffprobe):
                output = staged_source.with_suffix(".flac")
                output.write_bytes(b"encoded fixture")
                destination.write_bytes(b"another writer")
                return output, {"bit_depth": 16, "sample_rate": 44100}

            args = argparse.Namespace(command="convert", source=str(source), destination=str(destination))
            with patch("samery_flac.audio.to_flac", side_effect=convert):
                with self.assertRaisesRegex(EngineError, "destination already exists"):
                    asyncio.run(run(args))
            self.assertEqual(destination.read_bytes(), b"another writer")
            self.assertEqual(list(root.glob(".samery-convert-*")), [])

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
