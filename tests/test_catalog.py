"""Offline tests for ordered Apple Music catalog lists."""
import asyncio
import unittest
from unittest.mock import AsyncMock

from samery_flac.catalog import collect


def song(identifier, name):
    return {"id": identifier, "type": "songs", "attributes": {"name": name}}


def playlist(rows, next_uri=None):
    return {"data": [{"attributes": {"name": "Fixture"}, "relationships": {
        "tracks": {"data": rows, "next": next_uri, "href": "/v1/catalog/us/playlists/pl.fixture/tracks"}
    }}]}


class CatalogTest(unittest.TestCase):
    def test_playlist_keeps_repeated_tracks_across_pages(self):
        api = AsyncMock()
        api.get_playlist.return_value = playlist([song("1", "First"), song("2", "Second")], "/page/2")
        api.get_extended_api_data.return_value = {"data": [song("1", "First")]}
        plan = asyncio.run(collect(api, "https://music.apple.com/us/playlist/pl.fixture"))
        self.assertEqual([track["id"] for track in plan["tracks"]], ["1", "2", "1"])
        self.assertEqual(plan["total_catalog_rows"], 3)
        self.assertEqual(plan["unsupported"], 0)

    def test_catalog_rejects_malformed_and_nonadvancing_pages(self):
        for page in ({"data": "invalid"}, {"data": [None]}, {"data": [], "next": "/page/3"},
                     {"data": [song("2", "Second")], "next": "/page/2"}):
            with self.subTest(page=page):
                api = AsyncMock()
                api.get_playlist.return_value = playlist([song("1", "First")], "/page/2")
                api.get_extended_api_data.return_value = page
                with self.assertRaisesRegex(ValueError, "catalog_pagination_invalid"):
                    asyncio.run(collect(api, "https://music.apple.com/us/playlist/pl.fixture"))

    def test_catalog_stops_before_requesting_beyond_the_track_limit(self):
        api = AsyncMock()
        api.get_playlist.return_value = playlist([song(str(i), "Fixture") for i in range(2000)], "/next")
        with self.assertRaisesRegex(ValueError, "catalog_pagination_invalid"):
            asyncio.run(collect(api, "https://music.apple.com/us/playlist/pl.fixture"))
        api.get_extended_api_data.assert_not_awaited()
