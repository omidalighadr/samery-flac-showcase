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
